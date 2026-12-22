"""
FinMind Data Provider

Provides Taiwan stock data from FinMind API (free, no rate limits).

Features:
- Historical price/volume data
- Institutional investor trading data
- Financial statements
- Revenue data
- No rate limits!

API Documentation: https://finmind.github.io/
"""

from typing import Dict, Any, List
import logging
import os
from datetime import datetime, timedelta
import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

try:
    from FinMind.data import DataLoader
    FINMIND_AVAILABLE = True
except ImportError:
    FINMIND_AVAILABLE = False

from .base_provider import BaseDataProvider

logger = logging.getLogger(__name__)


class FinMindProvider(BaseDataProvider):
    """FinMind provider for Taiwan stock data"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)

        if not FINMIND_AVAILABLE:
            logger.warning("FinMind package not installed. Run: pip install FinMind")
            self.enabled = False
            return

        # Get API token from environment variable (optional but recommended for higher rate limits)
        api_token = os.getenv('FINMIND_API_TOKEN', '')

        if api_token:
            self.dl = DataLoader()
            self.dl.login_by_token(api_token=api_token)
            logger.info("FinMind provider initialized with API token")
        else:
            self.dl = DataLoader()
            logger.info("FinMind provider initialized (no API token - using free tier)")

        # Timeout for each API call (default: 15 seconds)
        self.timeout = self.config.get('timeout', 15)
        self.executor = ThreadPoolExecutor(max_workers=4)

        self.enabled = True

    def _fetch_with_timeout(self, func, *args, **kwargs):
        """Execute FinMind API call with timeout protection"""
        try:
            future = self.executor.submit(func, *args, **kwargs)
            return future.result(timeout=self.timeout)
        except FuturesTimeoutError:
            logger.warning(f"FinMind API call timed out after {self.timeout}s")
            return None
        except Exception as e:
            logger.warning(f"FinMind API call failed: {e}")
            return None

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch data from FinMind API

        Args:
            symbol: Stock symbol (Taiwan stocks only, e.g., '2330')
            **kwargs: Additional parameters

        Returns:
            Dictionary with price data, institutional trading, financials
        """
        if not self.enabled:
            return {"status": "disabled", "message": "FinMind not installed"}

        # Only support Taiwan stocks (4-digit numeric)
        if not (symbol.isdigit() and len(symbol) == 4):
            logger.debug(f"FinMind: Skipping non-Taiwan stock {symbol}")
            return {"status": "unsupported", "message": "Only Taiwan stocks supported"}

        try:
            data = {}

            # Get date range (default: last 3 months)
            lookback_days = self.config.get('lookback_days', 90)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=lookback_days)

            date_format = '%Y-%m-%d'
            start_str = start_date.strftime(date_format)
            end_str = end_date.strftime(date_format)

            # 1. Daily price data
            if self.config.get('include_price', True):
                try:
                    price_df = self._fetch_with_timeout(
                        self.dl.taiwan_stock_daily,
                        stock_id=symbol,
                        start_date=start_str,
                        end_date=end_str
                    )
                    if price_df is not None and not price_df.empty:
                        data['price'] = price_df
                        logger.debug(f"FinMind: Fetched {len(price_df)} days of price data for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to fetch price data for {symbol}: {e}")

            # 2. Institutional investors trading
            if self.config.get('include_institutional', True):
                try:
                    inst_df = self._fetch_with_timeout(
                        self.dl.taiwan_stock_institutional_investors,
                        stock_id=symbol,
                        start_date=start_str,
                        end_date=end_str
                    )
                    if inst_df is not None and not inst_df.empty:
                        data['institutional'] = inst_df
                        logger.debug(f"FinMind: Fetched institutional data for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to fetch institutional data for {symbol}: {e}")

            # 3. Financial statements (quarterly) - Income Statement
            if self.config.get('include_financials', True):
                try:
                    # Get last 4 quarters
                    financials_df = self._fetch_with_timeout(
                        self.dl.taiwan_stock_financial_statement,
                        stock_id=symbol,
                        start_date=(end_date - timedelta(days=540)).strftime(date_format)  # ~18 months
                    )
                    if financials_df is not None and not financials_df.empty:
                        data['financials'] = financials_df
                        logger.debug(f"FinMind: Fetched financial statements for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to fetch financials for {symbol}: {e}")

                # Also get balance sheet for additional ratios (P/B, D/E, etc.)
                try:
                    balance_sheet_df = self._fetch_with_timeout(
                        self.dl.taiwan_stock_balance_sheet,
                        stock_id=symbol,
                        start_date=(end_date - timedelta(days=540)).strftime(date_format)
                    )
                    if balance_sheet_df is not None and not balance_sheet_df.empty:
                        data['balance_sheet'] = balance_sheet_df
                        logger.debug(f"FinMind: Fetched balance sheet for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to fetch balance sheet for {symbol}: {e}")

            # 4. Monthly revenue
            if self.config.get('include_revenue', True):
                try:
                    revenue_df = self._fetch_with_timeout(
                        self.dl.taiwan_stock_month_revenue,
                        stock_id=symbol,
                        start_date=(end_date - timedelta(days=365)).strftime(date_format)  # Last year
                    )
                    if revenue_df is not None and not revenue_df.empty:
                        data['revenue'] = revenue_df
                        logger.debug(f"FinMind: Fetched revenue data for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to fetch revenue for {symbol}: {e}")

            if not data:
                logger.info(f"FinMind: No data available for {symbol}")
                return {"status": "no_data"}

            # Calculate technical indicators from price data
            if 'price' in data and not data['price'].empty:
                try:
                    data['technical_indicators'] = self._calculate_technical_indicators(data['price'])
                    logger.debug(f"FinMind: Calculated technical indicators for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to calculate technical indicators for {symbol}: {e}")
                    data['technical_indicators'] = {}

            # Calculate financial ratios (P/E, P/B, D/E, ROE, margins, etc.)
            if ('financials' in data or 'balance_sheet' in data) and 'price' in data:
                try:
                    data['financial_ratios'] = self._calculate_financial_ratios(
                        data.get('financials'),
                        data.get('balance_sheet'),
                        data.get('price'),
                        symbol
                    )
                    logger.debug(f"FinMind: Calculated financial ratios for {symbol}")
                except Exception as e:
                    logger.warning(f"FinMind: Failed to calculate financial ratios for {symbol}: {e}")
                    data['financial_ratios'] = {}

            data['status'] = 'ok'
            logger.info(f"FinMind: Successfully fetched {len(data)-1} data types for {symbol}")
            return data

        except Exception as e:
            logger.error(f"FinMind: Error fetching data for {symbol}: {e}")
            return {"status": "error", "message": str(e)}

    def _calculate_technical_indicators(self, price_df) -> Dict[str, Any]:
        """Calculate technical indicators from FinMind price data"""
        import pandas as pd

        if price_df.empty or len(price_df) < 20:
            return {}

        indicators = {}

        try:
            # Convert to pandas Series for calculations
            close_prices = pd.Series(price_df['close'].values, index=price_df.index)
            high_prices = pd.Series(price_df['max'].values, index=price_df.index)
            low_prices = pd.Series(price_df['min'].values, index=price_df.index)
            volumes = pd.Series(price_df['Trading_Volume'].values, index=price_df.index)

            # Moving Averages
            if len(close_prices) >= 5:
                indicators['sma_5'] = float(close_prices.rolling(window=5).mean().iloc[-1])
            if len(close_prices) >= 10:
                indicators['sma_10'] = float(close_prices.rolling(window=10).mean().iloc[-1])
            if len(close_prices) >= 20:
                indicators['sma_20'] = float(close_prices.rolling(window=20).mean().iloc[-1])
            if len(close_prices) >= 50:
                indicators['sma_50'] = float(close_prices.rolling(window=50).mean().iloc[-1])

            # Exponential Moving Averages
            if len(close_prices) >= 12:
                indicators['ema_12'] = float(close_prices.ewm(span=12).mean().iloc[-1])
            if len(close_prices) >= 26:
                indicators['ema_26'] = float(close_prices.ewm(span=26).mean().iloc[-1])

            # MACD
            if len(close_prices) >= 26:
                ema_12 = close_prices.ewm(span=12).mean()
                ema_26 = close_prices.ewm(span=26).mean()
                macd = ema_12 - ema_26
                signal = macd.ewm(span=9).mean()
                indicators['macd'] = float(macd.iloc[-1])
                indicators['macd_signal'] = float(signal.iloc[-1])
                indicators['macd_histogram'] = float((macd - signal).iloc[-1])

            # RSI
            if len(close_prices) >= 14:
                delta = close_prices.diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                indicators['rsi'] = float(100 - (100 / (1 + rs.iloc[-1])))

            # Bollinger Bands
            if len(close_prices) >= 20:
                sma_20 = close_prices.rolling(window=20).mean()
                std_20 = close_prices.rolling(window=20).std()
                indicators['bb_upper'] = float((sma_20 + (std_20 * 2)).iloc[-1])
                indicators['bb_middle'] = float(sma_20.iloc[-1])
                indicators['bb_lower'] = float((sma_20 - (std_20 * 2)).iloc[-1])
                current_price = float(close_prices.iloc[-1])
                indicators['bb_position'] = (current_price - indicators['bb_lower']) / (indicators['bb_upper'] - indicators['bb_lower'])

            # Volume indicators
            if len(volumes) >= 20:
                indicators['avg_volume_20d'] = float(volumes.rolling(window=20).mean().iloc[-1])
                indicators['volume_ratio'] = float(volumes.iloc[-1] / indicators['avg_volume_20d'])

            # Advanced Volume Indicators
            # 1. OBV (On-Balance Volume)
            if len(close_prices) >= 2:
                obv = pd.Series(0.0, index=close_prices.index)
                for i in range(1, len(close_prices)):
                    if close_prices.iloc[i] > close_prices.iloc[i-1]:
                        obv.iloc[i] = obv.iloc[i-1] + volumes.iloc[i]
                    elif close_prices.iloc[i] < close_prices.iloc[i-1]:
                        obv.iloc[i] = obv.iloc[i-1] - volumes.iloc[i]
                    else:
                        obv.iloc[i] = obv.iloc[i-1]
                indicators['obv'] = float(obv.iloc[-1])

                # OBV trend (5-day change)
                if len(obv) >= 5:
                    obv_change = obv.iloc[-1] - obv.iloc[-5]
                    indicators['obv_trend'] = 'bullish' if obv_change > 0 else 'bearish' if obv_change < 0 else 'neutral'

            # 2. A/D Line (Accumulation/Distribution)
            if len(close_prices) >= 1 and len(high_prices) >= 1 and len(low_prices) >= 1:
                # Calculate CLV (Close Location Value)
                high_low_diff = high_prices - low_prices
                # Avoid division by zero
                high_low_diff = high_low_diff.replace(0, 0.000001)
                clv = ((close_prices - low_prices) - (high_prices - close_prices)) / high_low_diff

                # Calculate A/D Line
                ad_line = (clv * volumes).cumsum()
                indicators['ad_line'] = float(ad_line.iloc[-1])

                # A/D trend (5-day change)
                if len(ad_line) >= 5:
                    ad_change = ad_line.iloc[-1] - ad_line.iloc[-5]
                    indicators['ad_trend'] = 'bullish' if ad_change > 0 else 'bearish' if ad_change < 0 else 'neutral'

            # 3. CMF (Chaikin Money Flow)
            if len(close_prices) >= 20:
                # Calculate Money Flow Volume
                high_low_diff = high_prices - low_prices
                high_low_diff = high_low_diff.replace(0, 0.000001)
                clv = ((close_prices - low_prices) - (high_prices - close_prices)) / high_low_diff
                mfv = clv * volumes

                # Calculate CMF
                cmf = mfv.rolling(window=20).sum() / volumes.rolling(window=20).sum()
                indicators['cmf'] = float(cmf.iloc[-1])
                indicators['cmf_signal'] = 'bullish' if cmf.iloc[-1] > 0 else 'bearish' if cmf.iloc[-1] < 0 else 'neutral'

            # 4. VPT (Volume Price Trend)
            if len(close_prices) >= 2:
                vpt = pd.Series(0.0, index=close_prices.index)
                for i in range(1, len(close_prices)):
                    if close_prices.iloc[i-1] != 0:  # Avoid division by zero
                        price_change_pct = (close_prices.iloc[i] - close_prices.iloc[i-1]) / close_prices.iloc[i-1]
                        vpt.iloc[i] = vpt.iloc[i-1] + volumes.iloc[i] * price_change_pct
                    else:
                        vpt.iloc[i] = vpt.iloc[i-1]
                indicators['vpt'] = float(vpt.iloc[-1])

                # VPT trend (5-day change)
                if len(vpt) >= 5:
                    vpt_change = vpt.iloc[-1] - vpt.iloc[-5]
                    indicators['vpt_trend'] = 'bullish' if vpt_change > 0 else 'bearish' if vpt_change < 0 else 'neutral'

            # 5. Volume Oscillator
            if len(volumes) >= 20:
                vol_ma_5 = volumes.rolling(window=5).mean()
                vol_ma_20 = volumes.rolling(window=20).mean()
                vol_oscillator = (vol_ma_5 - vol_ma_20) / vol_ma_20 * 100
                indicators['volume_oscillator'] = float(vol_oscillator.iloc[-1])
                indicators['vol_osc_signal'] = 'increasing' if vol_oscillator.iloc[-1] > 0 else 'decreasing'

            # 6. Volume Surge Detection
            if len(volumes) >= 20:
                vol_mean = volumes.rolling(window=20).mean().iloc[-1]
                vol_std = volumes.rolling(window=20).std().iloc[-1]
                current_vol = volumes.iloc[-1]

                if vol_std > 0:
                    vol_z_score = (current_vol - vol_mean) / vol_std
                    indicators['volume_z_score'] = float(vol_z_score)
                    indicators['volume_surge'] = bool(vol_z_score > 2)

                    if vol_z_score > 2:
                        indicators['volume_surge_level'] = 'high'
                    elif vol_z_score > 1:
                        indicators['volume_surge_level'] = 'moderate'
                    else:
                        indicators['volume_surge_level'] = 'normal'

            # Regime Detection
            # 1. Volatility Regime (based on ATR percentile)
            if len(close_prices) >= 60:
                # Calculate ATR
                high_low = high_prices - low_prices
                high_close = abs(high_prices - close_prices.shift(1))
                low_close = abs(low_prices - close_prices.shift(1))
                true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
                atr = true_range.rolling(window=14).mean()

                # Calculate ATR percentile over last 60 days
                atr_60d = atr.tail(60)
                atr_current = atr.iloc[-1]
                atr_percentile = ((atr_current - atr_60d.min()) / (atr_60d.max() - atr_60d.min()) * 100) if (atr_60d.max() - atr_60d.min()) > 0 else 50

                indicators['volatility_regime'] = (
                    'low' if atr_percentile < 33 else
                    'normal' if atr_percentile < 67 else
                    'high'
                )
                indicators['volatility_percentile'] = float(atr_percentile)

            # 2. Trend Regime (based on price momentum and moving averages)
            if len(close_prices) >= 50:
                current_price = close_prices.iloc[-1]
                sma_20 = close_prices.rolling(window=20).mean().iloc[-1]
                sma_50 = close_prices.rolling(window=50).mean().iloc[-1]

                # Calculate 20-day price change percentage
                price_20d_change = ((current_price - close_prices.iloc[-20]) / close_prices.iloc[-20]) * 100

                # Classify trend based on moving averages and momentum
                if current_price > sma_20 > sma_50 and price_20d_change > 5:
                    indicators['trend_regime'] = 'strong_up'
                elif current_price > sma_20 and price_20d_change > 0:
                    indicators['trend_regime'] = 'weak_up'
                elif current_price < sma_20 < sma_50 and price_20d_change < -5:
                    indicators['trend_regime'] = 'strong_down'
                elif current_price < sma_20 and price_20d_change < 0:
                    indicators['trend_regime'] = 'weak_down'
                else:
                    indicators['trend_regime'] = 'sideways'

                indicators['trend_momentum'] = float(price_20d_change)

            # 3. Volume Regime (already have volume data)
            if len(volumes) >= 20:
                avg_vol_20d = volumes.rolling(window=20).mean().iloc[-1]
                current_vol = volumes.iloc[-1]
                vol_ratio = current_vol / avg_vol_20d if avg_vol_20d > 0 else 1

                indicators['volume_regime'] = 'above_average' if vol_ratio > 1.2 else 'below_average' if vol_ratio < 0.8 else 'average'
                indicators['volume_vs_average'] = float(vol_ratio)

            # Cross-Asset Correlations
            # TSMC Correlation (2330 drives Taiwan market - 30% of market cap)
            if len(close_prices) >= 30:
                try:
                    # Calculate TSMC correlation for all stocks except TSMC itself
                    current_symbol = price_df.iloc[0]['stock_id'] if 'stock_id' in price_df.columns else None

                    if current_symbol and current_symbol != '2330':
                        # Fetch TSMC data for correlation
                        tsmc_df = self._fetch_with_timeout(
                            self.dl.taiwan_stock_daily,
                            stock_id='2330',
                            start_date=price_df['date'].min().strftime('%Y-%m-%d'),
                            end_date=price_df['date'].max().strftime('%Y-%m-%d')
                        )

                        if tsmc_df is not None and not tsmc_df.empty:
                            # Merge on date for aligned comparison
                            merged = price_df[['date', 'close']].merge(
                                tsmc_df[['date', 'close']],
                                on='date',
                                suffixes=('_stock', '_tsmc')
                            )

                            if len(merged) >= 30:
                                # Calculate daily returns
                                stock_returns = merged['close_stock'].pct_change().dropna()
                                tsmc_returns = merged['close_tsmc'].pct_change().dropna()

                                # Calculate correlation
                                if len(stock_returns) >= 20:
                                    correlation = stock_returns.corr(tsmc_returns)

                                    if not pd.isna(correlation):
                                        indicators['tsmc_correlation'] = float(correlation)

                                        # Classify correlation strength
                                        if correlation > 0.7:
                                            indicators['tsmc_correlation_strength'] = 'strong_positive'
                                        elif correlation > 0.3:
                                            indicators['tsmc_correlation_strength'] = 'moderate_positive'
                                        elif correlation > -0.3:
                                            indicators['tsmc_correlation_strength'] = 'weak'
                                        else:
                                            indicators['tsmc_correlation_strength'] = 'negative'

                                        logger.debug(f"Calculated TSMC correlation: {correlation:.3f}")
                except Exception as e:
                    logger.debug(f"Could not calculate TSMC correlation: {e}")

            # USD/TWD Correlation Note:
            # USD/TWD data comes from FRED provider (separate data source)
            # The correlation is calculated in the aggregation layer where both
            # FinMind stock data and FRED USD/TWD data are available
            # This prevents duplicate FRED API calls within FinMind provider

        except Exception as e:
            logger.warning(f"Error calculating technical indicators: {e}")
            return {}

        return indicators

    def _calculate_financial_ratios(self, financials_df, balance_sheet_df, price_df, symbol: str) -> Dict[str, Any]:
        """
        Calculate comprehensive financial ratios to replace YFinance metrics

        Calculates:
        - P/E Ratio, Forward P/E
        - Price to Book (P/B)
        - Debt to Equity (D/E)
        - Return on Equity (ROE)
        - Profit Margin, Operating Margin
        - Earnings Growth
        - 52-week High/Low
        """
        ratios = {}

        try:
            import pandas as pd

            # Get current price from most recent price data
            current_price = None
            if price_df is not None and not price_df.empty:
                current_price = float(price_df['close'].iloc[-1])
                ratios['current_price'] = current_price

                # Calculate 52-week high/low
                if len(price_df) >= 250:  # ~1 year of trading days
                    ratios['52_week_high'] = float(price_df['max'].tail(250).max())
                    ratios['52_week_low'] = float(price_df['min'].tail(250).min())

            # Helper function to get latest value from long-format dataframe
            def get_latest_value(df, metric_type):
                if df is None or df.empty:
                    return None
                filtered = df[df['type'] == metric_type]
                if filtered.empty:
                    return None
                # Get most recent date
                latest = filtered.loc[filtered['date'].idxmax()]
                return float(latest['value']) if not pd.isna(latest['value']) else None

            # Extract key financial metrics from income statement
            if financials_df is not None and not financials_df.empty:
                revenue = get_latest_value(financials_df, 'Revenue')
                net_income = get_latest_value(financials_df, 'IncomeAfterTaxes')
                operating_income = get_latest_value(financials_df, 'OperatingIncome')
                eps = get_latest_value(financials_df, 'EPS')

                # Profit Margin = Net Income / Revenue
                if revenue and net_income and revenue > 0:
                    ratios['profit_margin'] = (net_income / revenue) * 100

                # Operating Margin = Operating Income / Revenue
                if revenue and operating_income and revenue > 0:
                    ratios['operating_margin'] = (operating_income / revenue) * 100

                # P/E Ratio = Price / EPS
                if current_price and eps and eps > 0:
                    ratios['pe_ratio'] = current_price / eps

                # Earnings Growth (YoY)
                # Get income from same quarter last year
                try:
                    income_data = financials_df[financials_df['type'] == 'IncomeAfterTaxes'].sort_values('date')
                    if len(income_data) >= 2:
                        latest_income = float(income_data.iloc[-1]['value'])
                        prev_income = float(income_data.iloc[-2]['value'])
                        if prev_income > 0:
                            ratios['earnings_growth'] = ((latest_income - prev_income) / prev_income) * 100
                except Exception:
                    pass

            # Extract key balance sheet metrics
            if balance_sheet_df is not None and not balance_sheet_df.empty:
                total_assets = get_latest_value(balance_sheet_df, 'TotalAssets')
                total_liabilities = get_latest_value(balance_sheet_df, 'Liabilities')
                total_equity = get_latest_value(balance_sheet_df, 'EquityAttributableToOwnersOfParent')

                # Debt to Equity = Total Liabilities / Total Equity
                if total_liabilities and total_equity and total_equity > 0:
                    ratios['debt_to_equity'] = total_liabilities / total_equity

                # Price to Book = Price / Book Value Per Share
                # Book Value Per Share = Total Equity / Shares Outstanding
                # We can get Book Value directly from equity
                if current_price and total_equity and total_equity > 0:
                    # For Taiwan stocks, try to estimate shares outstanding from EPS and Net Income
                    if financials_df is not None and not financials_df.empty:
                        eps_value = get_latest_value(financials_df, 'EPS')
                        net_income_value = get_latest_value(financials_df, 'IncomeAfterTaxes')

                        if eps_value and net_income_value and eps_value > 0:
                            # Shares Outstanding = Net Income / EPS
                            shares_outstanding = net_income_value / eps_value
                            book_value_per_share = total_equity / shares_outstanding
                            ratios['price_to_book'] = current_price / book_value_per_share

                # Return on Equity (ROE) = Net Income / Shareholders' Equity
                if financials_df is not None and not financials_df.empty:
                    net_income_roe = get_latest_value(financials_df, 'IncomeAfterTaxes')
                    if net_income_roe and total_equity and total_equity > 0:
                        ratios['return_on_equity'] = (net_income_roe / total_equity) * 100

            logger.debug(f"FinMind: Calculated {len(ratios)} financial ratios for {symbol}")
            return ratios

        except Exception as e:
            logger.warning(f"FinMind: Error calculating financial ratios for {symbol}: {e}")
            return {}

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """Format FinMind data for RAG"""
        documents = []

        if data.get('status') != 'ok':
            return documents

        # Format price data summary
        if 'price' in data and not data['price'].empty:
            df = data['price']
            latest = df.iloc[-1]
            oldest = df.iloc[0]

            # Calculate price change
            price_change = ((latest['close'] - oldest['close']) / oldest['close']) * 100

            # Calculate average volume
            avg_volume = df['Trading_Volume'].mean()

            # Get the date of the latest data
            latest_date = latest.get('date', 'Unknown')

            text = f"""FinMind Taiwan Stock Data for {symbol}:

⚠️ WARNING: DO NOT USE THESE PRICES FOR "current_price" FIELD ⚠️
This section contains HISTORICAL CLOSING PRICES ONLY (last trading day: {latest_date})
For REAL-TIME CURRENT PRICE → Use TWSE MIS API "REAL-TIME PRICE DATA" section ONLY

HISTORICAL PRICE REFERENCE (Date: {latest_date}):
- Last Historical Close: NT${latest['close']:.2f} ⚠️ (OUTDATED - not real-time)
- Volume: {latest['Trading_Volume']:,.0f} shares
- Day High: NT${latest['max']:.2f}
- Day Low: NT${latest['min']:.2f}

Recent Trend ({len(df)} trading days):
- Period Change: {price_change:+.2f}%
- Average Volume: {avg_volume:,.0f} shares
- Period High: NT${df['max'].max():.2f}
- Period Low: NT${df['min'].min():.2f}

Price Trend Direction: {'Upward' if price_change > 0 else 'Downward'}

📌 REMINDER: ALL prices in this section are HISTORICAL. Use TWSE MIS real-time price for "current_price"."""

            documents.append({
                "text": text,
                "metadata": {
                    "symbol": symbol,
                    "type": "price_summary",
                    "source": "finmind",
                    "data_provider": "finmind"
                }
            })

        # Format technical indicators
        if 'technical_indicators' in data and data['technical_indicators']:
            indicators = data['technical_indicators']

            text_parts = [f"Technical Analysis for {symbol} (FinMind Data):"]

            # Moving Averages
            if 'sma_5' in indicators:
                text_parts.append(f"5-day SMA: NT${indicators['sma_5']:.2f}")
            if 'sma_10' in indicators:
                text_parts.append(f"10-day SMA: NT${indicators['sma_10']:.2f}")
            if 'sma_20' in indicators:
                text_parts.append(f"20-day SMA: NT${indicators['sma_20']:.2f}")
            if 'sma_50' in indicators:
                text_parts.append(f"50-day SMA: NT${indicators['sma_50']:.2f}")

            # MACD
            if 'macd' in indicators:
                text_parts.append(f"MACD: {indicators['macd']:.2f}")
                text_parts.append(f"MACD Signal: {indicators['macd_signal']:.2f}")
                text_parts.append(f"MACD Histogram: {indicators['macd_histogram']:.2f}")

            # RSI
            if 'rsi' in indicators:
                rsi_val = indicators['rsi']
                rsi_signal = "Overbought" if rsi_val > 70 else "Oversold" if rsi_val < 30 else "Neutral"
                text_parts.append(f"RSI (14): {rsi_val:.2f} - {rsi_signal}")

            # Bollinger Bands
            if 'bb_upper' in indicators:
                text_parts.append(f"Bollinger Upper: NT${indicators['bb_upper']:.2f}")
                text_parts.append(f"Bollinger Middle: NT${indicators['bb_middle']:.2f}")
                text_parts.append(f"Bollinger Lower: NT${indicators['bb_lower']:.2f}")
                bb_pos = indicators.get('bb_position', 0.5)
                bb_signal = "Near Upper Band" if bb_pos > 0.8 else "Near Lower Band" if bb_pos < 0.2 else "Mid-Range"
                text_parts.append(f"BB Position: {bb_signal}")

            # Volume
            if 'volume_ratio' in indicators:
                vol_ratio = indicators['volume_ratio']
                vol_signal = "High Volume" if vol_ratio > 1.5 else "Low Volume" if vol_ratio < 0.5 else "Normal Volume"
                text_parts.append(f"Volume Ratio: {vol_ratio:.2f}x - {vol_signal}")

            # Advanced Volume Indicators
            if 'obv' in indicators:
                text_parts.append(f"OBV (On-Balance Volume): {indicators['obv']:,.0f}")
                if 'obv_trend' in indicators:
                    text_parts.append(f"OBV Trend: {indicators['obv_trend'].capitalize()}")

            if 'ad_line' in indicators:
                text_parts.append(f"A/D Line: {indicators['ad_line']:,.0f}")
                if 'ad_trend' in indicators:
                    text_parts.append(f"A/D Trend: {indicators['ad_trend'].capitalize()}")

            if 'cmf' in indicators:
                text_parts.append(f"Chaikin Money Flow: {indicators['cmf']:.3f}")
                if 'cmf_signal' in indicators:
                    text_parts.append(f"CMF Signal: {indicators['cmf_signal'].capitalize()}")

            if 'vpt' in indicators:
                text_parts.append(f"Volume Price Trend: {indicators['vpt']:,.0f}")
                if 'vpt_trend' in indicators:
                    text_parts.append(f"VPT Trend: {indicators['vpt_trend'].capitalize()}")

            if 'volume_oscillator' in indicators:
                text_parts.append(f"Volume Oscillator: {indicators['volume_oscillator']:.2f}%")
                if 'vol_osc_signal' in indicators:
                    text_parts.append(f"Volume Trend: {indicators['vol_osc_signal'].capitalize()}")

            if 'volume_surge' in indicators:
                surge_status = "YES (High volume surge detected!)" if indicators['volume_surge'] else "No"
                text_parts.append(f"Volume Surge: {surge_status}")
                if 'volume_z_score' in indicators:
                    text_parts.append(f"Volume Z-Score: {indicators['volume_z_score']:.2f}")
                if 'volume_surge_level' in indicators:
                    text_parts.append(f"Volume Level: {indicators['volume_surge_level'].capitalize()}")

            # Regime Detection
            if 'volatility_regime' in indicators:
                text_parts.append(f"\nVolatility Regime: {indicators['volatility_regime'].upper()}")
                if 'volatility_percentile' in indicators:
                    text_parts.append(f"Volatility Percentile: {indicators['volatility_percentile']:.1f}%")

            if 'trend_regime' in indicators:
                trend_display = indicators['trend_regime'].replace('_', ' ').title()
                text_parts.append(f"Trend Regime: {trend_display}")
                if 'trend_momentum' in indicators:
                    text_parts.append(f"Trend Momentum (20d): {indicators['trend_momentum']:+.2f}%")

            if 'volume_regime' in indicators:
                vol_regime_display = indicators['volume_regime'].replace('_', ' ').title()
                text_parts.append(f"Volume Regime: {vol_regime_display}")
                if 'volume_vs_average' in indicators:
                    text_parts.append(f"Volume vs Average: {indicators['volume_vs_average']:.2f}x")

            # Cross-Asset Correlations
            if 'tsmc_correlation' in indicators:
                corr = indicators['tsmc_correlation']
                text_parts.append(f"\nTSMC (2330) Correlation: {corr:.3f}")
                if 'tsmc_correlation_strength' in indicators:
                    strength = indicators['tsmc_correlation_strength'].replace('_', ' ').title()
                    text_parts.append(f"Correlation Strength: {strength}")
                    # Add investment insight
                    if corr > 0.7:
                        text_parts.append(f"NOTE: Stock moves strongly with TSMC - consider TSMC outlook in analysis")
                    elif corr < -0.3:
                        text_parts.append(f"NOTE: Stock moves inversely to TSMC - potential diversification benefit")

            text = "\n".join(text_parts)

            documents.append({
                "text": text,
                "metadata": {
                    "symbol": symbol,
                    "type": "technical_indicators",
                    "source": "finmind",
                    "data_provider": "finmind"
                }
            })

        # Format institutional trading
        if 'institutional' in data and not data['institutional'].empty:
            df = data['institutional']
            latest = df.iloc[-1]

            # Sum up different institutional investors
            foreign_buy = latest.get('Foreign_Investor_Buy', 0)
            foreign_sell = latest.get('Foreign_Investor_Sell', 0)
            foreign_net = foreign_buy - foreign_sell

            trust_buy = latest.get('Investment_Trust_Buy', 0)
            trust_sell = latest.get('Investment_Trust_Sell', 0)
            trust_net = trust_buy - trust_sell

            text = f"""FinMind Institutional Trading for {symbol} (Latest):

Foreign Investors:
- Net Position: {foreign_net:+,.0f} shares ({'Buying' if foreign_net > 0 else 'Selling'})

Investment Trust:
- Net Position: {trust_net:+,.0f} shares ({'Buying' if trust_net > 0 else 'Selling'})

Institutional Sentiment: {'Positive (net buying)' if (foreign_net + trust_net) > 0 else 'Negative (net selling)'}"""

            documents.append({
                "text": text,
                "metadata": {
                    "symbol": symbol,
                    "type": "institutional_trading",
                    "source": "finmind",
                    "data_provider": "finmind"
                }
            })

        # Format financial summary
        if 'financials' in data and not data['financials'].empty:
            df = data['financials']

            # FinMind returns data in long format: columns are ['date', 'stock_id', 'type', 'value', 'origin_name']
            # Get unique metrics available
            try:
                if 'type' in df.columns:
                    unique_types = df['type'].unique()

                    text = f"""FinMind Financial Data for {symbol}:

Available Financial Metrics: {len(unique_types)} types
Most Recent Financial Period: {df['date'].max() if 'date' in df.columns else 'N/A'}

Sample Key Metrics:
"""
                    # Show sample of important metrics (first 8)
                    for metric_type in list(unique_types)[:8]:
                        metric_data = df[df['type'] == metric_type].tail(1)
                        if not metric_data.empty:
                            value = metric_data.iloc[0]['value']
                            text += f"- {metric_type}: {value}\n"

                    text += "\nComprehensive financial data available via FinMind"

                    documents.append({
                        "text": text,
                        "metadata": {
                            "symbol": symbol,
                            "type": "financial_summary",
                            "source": "finmind",
                            "data_provider": "finmind"
                        }
                    })
            except Exception as e:
                logger.warning(f"FinMind: Failed to format financial data for {symbol}: {e}")

        # Format revenue trend
        if 'revenue' in data and not data['revenue'].empty:
            df = data['revenue'].tail(12)  # Last 12 months
            latest = df.iloc[-1]
            yoy_growth = latest.get('Revenue_Growth_YoY', 0)

            text = f"""FinMind Monthly Revenue for {symbol}:

Latest Month Revenue: NT${latest.get('Revenue', 0):,.0f}
Year-over-Year Growth: {yoy_growth:+.2f}%

Revenue Trend: {'Growing' if yoy_growth > 0 else 'Declining'}
Momentum: {'Strong' if abs(yoy_growth) > 10 else 'Moderate' if abs(yoy_growth) > 5 else 'Weak'}"""

            documents.append({
                "text": text,
                "metadata": {
                    "symbol": symbol,
                    "type": "revenue_trend",
                    "source": "finmind",
                    "data_provider": "finmind"
                }
            })

        # Format Financial Ratios (REPLACES YFINANCE METRICS)
        if 'financial_ratios' in data and data['financial_ratios']:
            ratios = data['financial_ratios']
            text_parts = [f"Financial Ratios for {symbol} (FinMind - Replaces YFinance):"]
            text_parts.append("")

            # Valuation Ratios
            if 'pe_ratio' in ratios:
                text_parts.append(f"P/E Ratio: {ratios['pe_ratio']:.2f}")
            if 'price_to_book' in ratios:
                text_parts.append(f"Price to Book: {ratios['price_to_book']:.2f}")

            text_parts.append("")

            # Profitability Metrics
            if 'profit_margin' in ratios:
                text_parts.append(f"Profit Margin: {ratios['profit_margin']:.2f}%")
            if 'operating_margin' in ratios:
                text_parts.append(f"Operating Margin: {ratios['operating_margin']:.2f}%")
            if 'return_on_equity' in ratios:
                text_parts.append(f"Return on Equity (ROE): {ratios['return_on_equity']:.2f}%")

            text_parts.append("")

            # Financial Health
            if 'debt_to_equity' in ratios:
                d_e = ratios['debt_to_equity']
                text_parts.append(f"Debt to Equity: {d_e:.2f}")
                if d_e < 0.5:
                    text_parts.append("  → Low leverage (Conservative)")
                elif d_e < 1.0:
                    text_parts.append("  → Moderate leverage")
                else:
                    text_parts.append("  → High leverage (Monitor risk)")

            text_parts.append("")

            # Growth Metrics
            if 'earnings_growth' in ratios:
                eg = ratios['earnings_growth']
                text_parts.append(f"Earnings Growth (QoQ): {eg:+.2f}%")

            # Price Range
            if '52_week_high' in ratios and '52_week_low' in ratios:
                text_parts.append("")
                text_parts.append(f"52-Week High: NT${ratios['52_week_high']:.2f}")
                text_parts.append(f"52-Week Low: NT${ratios['52_week_low']:.2f}")
                if 'current_price' in ratios:
                    high = ratios['52_week_high']
                    low = ratios['52_week_low']
                    curr = ratios['current_price']
                    range_position = ((curr - low) / (high - low)) * 100 if (high - low) > 0 else 50
                    text_parts.append(f"Current Position in Range: {range_position:.1f}%")

            text_parts.append("")
            text_parts.append("NOTE: These ratios are calculated from FinMind financial statements and replace YFinance data.")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "financial_ratios",
                    "source": "finmind",
                    "data_provider": "finmind",
                    "replaces": "yfinance"
                }
            })

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "FinMindProvider",
            "version": "2.0.0",  # Updated - now includes financial ratios
            "data_source": "FinMind API (Taiwan only)",
            "capabilities": [
                "price_data",
                "institutional_trading",
                "financial_statements",
                "balance_sheet",
                "revenue_data",
                "financial_ratios",  # NEW - replaces YFinance
                "technical_indicators"
            ],
            "financial_ratios": [
                "P/E Ratio",
                "Price to Book (P/B)",
                "Debt to Equity (D/E)",
                "Return on Equity (ROE)",
                "Profit Margin",
                "Operating Margin",
                "Earnings Growth",
                "52-Week High/Low"
            ],
            "replaces": "YFinance (all metrics now provided by FinMind)",
            "rate_limit": "No rate limits",
            "cache_duration": "30 minutes",
            "supported_markets": ["Taiwan Stock Exchange (TWSE)", "Taiwan OTC (TPEx)"]
        }
