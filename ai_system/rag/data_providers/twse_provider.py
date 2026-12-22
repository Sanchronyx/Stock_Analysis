"""
TWSE (Taiwan Stock Exchange) Provider

Provides Taiwan market-specific data for sentiment and market analysis:
- **Real-time stock prices** (TWSE MIS API - updates every 5 seconds during trading hours)
- Institutional buying/selling (三大法人買賣超)
- Market breadth (advance/decline ratio)
- Sector performance
- Put/Call ratios (when available)
- Market turnover and volume
- TAIEX performance

No API key required - uses public TWSE APIs
"""

from typing import Dict, Any, List, Optional
import requests
import time
from datetime import datetime, timedelta
import pandas as pd
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from .base_provider import BaseDataProvider

logger = logging.getLogger(__name__)


class TWSEProvider(BaseDataProvider):
    """Taiwan Stock Exchange provider for market sentiment data and real-time prices"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.base_url_rwd = "https://www.twse.com.tw/rwd/zh"
        self.base_url_legacy = "https://www.twse.com.tw"
        self.mis_url = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp"  # Real-time MIS API
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            "Referer": "https://www.twse.com.tw/",
            "Connection": "keep-alive",
        }

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch TWSE market sentiment data

        Args:
            symbol: Stock symbol (used for institutional data)
            **kwargs: Additional parameters
                - lookback_days: Number of days to analyze (default: 7)

        Returns:
            Dictionary with market sentiment indicators
        """
        try:
            # Get lookback from config first, then kwargs, default to 7
            lookback_days = kwargs.get('lookback_days', self.config.get('lookback_days', 7))

            # TWSE data is only available on trading days (Mon-Fri)
            # Calculate offset to get to last trading day
            now = datetime.now()
            weekday = now.weekday()  # 0=Mon, 6=Sun
            if weekday == 6:  # Sunday -> go back 2 days to Friday
                offset = 2
            elif weekday == 5:  # Saturday -> go back 1 day to Friday
                offset = 1
            elif weekday == 0:  # Monday -> go back 3 days to Friday
                offset = 3
            else:  # Tue-Fri -> go back 1 day (data usually ready next day)
                offset = 1

            end_date = now - timedelta(days=offset)
            start_date = end_date - timedelta(days=lookback_days)

            data = {
                "status": "ok",
                "symbol": symbol,
                "market_data": {},
                "institutional_data": {},
                "breadth_data": {},
                "metadata": {
                    "start_date": start_date.strftime("%Y-%m-%d"),
                    "end_date": end_date.strftime("%Y-%m-%d")
                }
            }

            # Parallel fetching for speed (3x faster)
            institutional = None
            market_data = None
            breadth = None

            with ThreadPoolExecutor(max_workers=3) as executor:
                # Submit all 3 API calls in parallel - pass end_date to ensure correct date range
                future_inst = executor.submit(self._fetch_institutional_trading, symbol, lookback_days, end_date)
                future_market = executor.submit(self._fetch_market_index, lookback_days, end_date)
                future_breadth = executor.submit(self._fetch_market_breadth, lookback_days, end_date)

                # Collect results with increased timeout (TWSE API can be slow)
                try:
                    institutional = future_inst.result(timeout=30)
                    if institutional:
                        data["institutional_data"] = institutional
                    else:
                        logger.info(f"TWSE: No institutional data available for {symbol}")
                except Exception as e:
                    logger.warning(f"TWSE: Failed to fetch institutional data for {symbol}: {str(e)}")

                try:
                    market_data = future_market.result(timeout=30)
                    if market_data:
                        data["market_data"] = market_data
                except Exception as e:
                    logger.warning(f"TWSE: Failed to fetch market data: {e}")

                try:
                    breadth = future_breadth.result(timeout=30)
                    if breadth:
                        data["breadth_data"] = breadth
                except Exception as e:
                    logger.warning(f"TWSE: Failed to fetch breadth data: {e}")

            # 4. Fetch real-time price (MIS API - fast, no impact on performance)
            realtime_price = self._fetch_realtime_price(symbol)
            if realtime_price:
                data["realtime_price"] = realtime_price

            # 5. Calculate sentiment indicators
            data["sentiment_indicators"] = self._calculate_sentiment_indicators(
                institutional, market_data, breadth
            )

            return data

        except Exception as e:
            logger.error(f"TWSE: Error fetching data: {e}")
            raise

    def _fetch_institutional_trading(self, symbol: str, days: int, end_date: datetime = None) -> Dict[str, Any]:
        """
        Fetch institutional trading data (三大法人買賣超)

        Returns data on Foreign Investors, Investment Trust, and Dealers
        """
        try:
            # Use provided end_date or fall back to now()
            if end_date is None:
                end_date = datetime.now()
            institutional_data = []

            # Fetch last N trading days
            for i in range(min(days, 30)):  # Limit to 30 days for API
                date = end_date - timedelta(days=i)
                date_str = date.strftime("%Y%m%d")

                # Skip weekends
                if date.weekday() >= 5:
                    continue

                try:
                    # Try RWD API first
                    url = f"{self.base_url_rwd}/fund/T86"
                    params = {
                        "date": date_str,
                        "selectType": "ALL",
                        "response": "json"
                    }

                    response = requests.get(url, params=params, headers=self.headers, timeout=8)

                    if response.status_code != 200:
                        # Try legacy API
                        url = f"{self.base_url_legacy}/fund/T86"
                        response = requests.get(url, params=params, headers=self.headers, timeout=8)

                    if response.status_code == 200:
                        json_data = response.json()

                        # Check if API returned data successfully
                        stat = json_data.get('stat', '')
                        if stat != 'OK':
                            logger.debug(f"TWSE: No data for {date_str}, stat={stat}")
                            continue

                        # Parse the data
                        if 'data' in json_data and json_data['data']:
                            fields = json_data.get('fields', [])
                            data_rows = json_data['data']

                            # Find our stock
                            for row in data_rows:
                                stock_code = row[0].strip() if len(row) > 0 else ""

                                if stock_code == symbol:
                                    # Extract institutional data
                                    # Typical structure: [code, name, foreign_buy, foreign_sell, foreign_net,
                                    #                     trust_buy, trust_sell, trust_net,
                                    #                     dealer_buy, dealer_sell, dealer_net, total_net]
                                    institutional_data.append({
                                        "date": date_str,
                                        "foreign_net": self._parse_number(row[4]) if len(row) > 4 else 0,
                                        "trust_net": self._parse_number(row[7]) if len(row) > 7 else 0,
                                        "dealer_net": self._parse_number(row[10]) if len(row) > 10 else 0,
                                        "total_net": self._parse_number(row[-1]) if len(row) > 11 else 0,
                                    })
                                    break

                    time.sleep(0.3)  # Rate limiting

                except Exception as e:
                    logger.debug(f"TWSE: Error fetching institutional data for {date_str}: {e}")
                    continue

            if not institutional_data:
                logger.info(f"TWSE: No institutional trading data found for {symbol} in last {days} days")
                return {}

            # Calculate aggregated statistics
            foreign_net_total = sum(d['foreign_net'] for d in institutional_data)
            trust_net_total = sum(d['trust_net'] for d in institutional_data)
            dealer_net_total = sum(d['dealer_net'] for d in institutional_data)
            total_net_total = sum(d['total_net'] for d in institutional_data)

            # Calculate recent trend (last 5 vs previous)
            recent_5 = institutional_data[:5] if len(institutional_data) >= 5 else institutional_data
            recent_total = sum(d['total_net'] for d in recent_5)

            return {
                "period_days": len(institutional_data),
                "foreign_investors_net": foreign_net_total,
                "investment_trust_net": trust_net_total,
                "dealers_net": dealer_net_total,
                "total_institutional_net": total_net_total,
                "recent_5day_net": recent_total,
                "daily_data": institutional_data[:10],  # Last 10 days detail
                "sentiment": "Bullish" if total_net_total > 0 else "Bearish" if total_net_total < 0 else "Neutral"
            }

        except Exception as e:
            logger.error(f"TWSE: Error in _fetch_institutional_trading: {e}")
            return {}

    def _fetch_market_index(self, days: int, end_date: datetime = None) -> Dict[str, Any]:
        """Fetch TAIEX index performance"""
        try:
            # Use provided end_date or fall back to now()
            if end_date is None:
                end_date = datetime.now()
            index_data = []

            for i in range(min(days, 30)):
                date = end_date - timedelta(days=i)
                date_str = date.strftime("%Y%m%d")

                if date.weekday() >= 5:
                    continue

                try:
                    url = f"{self.base_url_rwd}/afterTrading/MI_INDEX"
                    params = {
                        "date": date_str,
                        "type": "IND",
                        "response": "json"
                    }

                    response = requests.get(url, params=params, headers=self.headers, timeout=8)

                    if response.status_code == 200:
                        json_data = response.json()

                        # Check if API returned data successfully
                        stat = json_data.get('stat', '')
                        if stat != 'OK':
                            logger.debug(f"TWSE: No market index data for {date_str}, stat={stat}")
                            continue

                        # Extract TAIEX data
                        if 'data1' in json_data and json_data['data1']:
                            # data1 contains index data
                            for row in json_data['data1']:
                                if '發行量加權股價指數' in str(row[0]):
                                    index_data.append({
                                        "date": date_str,
                                        "close": self._parse_number(row[1]) if len(row) > 1 else 0,
                                        "change": self._parse_number(row[2]) if len(row) > 2 else 0,
                                    })
                                    break

                    time.sleep(0.3)

                except Exception as e:
                    logger.debug(f"TWSE: Error fetching index for {date_str}: {e}")
                    continue

            if not index_data:
                return {}

            # Calculate statistics
            latest = index_data[0] if index_data else {}
            change_pct = (latest.get('change', 0) / latest.get('close', 1)) * 100 if latest else 0

            # Calculate trend
            if len(index_data) >= 2:
                recent_avg = sum(d['close'] for d in index_data[:5]) / min(5, len(index_data))
                older_avg = sum(d['close'] for d in index_data[5:10]) / max(1, len(index_data[5:10]))
                trend_pct = ((recent_avg - older_avg) / older_avg) * 100 if older_avg else 0
            else:
                trend_pct = 0

            return {
                "latest_close": latest.get('close'),
                "latest_change": latest.get('change'),
                "latest_change_pct": change_pct,
                "trend_5d_vs_10d": trend_pct,
                "market_direction": "Up" if change_pct > 0 else "Down" if change_pct < 0 else "Flat"
            }

        except Exception as e:
            logger.error(f"TWSE: Error in _fetch_market_index: {e}")
            return {}

    def _fetch_market_breadth(self, days: int, end_date: datetime = None) -> Dict[str, Any]:
        """Fetch market breadth (advance/decline ratio)"""
        try:
            # Use provided end_date or fall back to now()
            if end_date is None:
                end_date = datetime.now()
            breadth_data = []

            for i in range(min(days, 10)):  # Last 10 days
                date = end_date - timedelta(days=i)
                date_str = date.strftime("%Y%m%d")

                if date.weekday() >= 5:
                    continue

                try:
                    url = f"{self.base_url_rwd}/afterTrading/MI_INDEX"
                    params = {
                        "date": date_str,
                        "type": "MS",
                        "response": "json"
                    }

                    response = requests.get(url, params=params, headers=self.headers, timeout=8)

                    if response.status_code == 200:
                        json_data = response.json()

                        # Check if API returned data successfully
                        stat = json_data.get('stat', '')
                        if stat != 'OK':
                            logger.debug(f"TWSE: No breadth data for {date_str}, stat={stat}")
                            continue

                        # Extract breadth data (上漲/下跌家數)
                        if 'data8' in json_data and json_data['data8']:
                            for row in json_data['data8']:
                                if '上漲(漲停)' in str(row[0]):
                                    advances = self._parse_number(row[1]) if len(row) > 1 else 0
                                elif '下跌(跌停)' in str(row[0]):
                                    declines = self._parse_number(row[1]) if len(row) > 1 else 0

                            if 'advances' in locals() and 'declines' in locals():
                                ad_ratio = advances / declines if declines > 0 else 0
                                breadth_data.append({
                                    "date": date_str,
                                    "advances": advances,
                                    "declines": declines,
                                    "ad_ratio": ad_ratio
                                })

                    time.sleep(0.3)

                except Exception as e:
                    logger.debug(f"TWSE: Error fetching breadth for {date_str}: {e}")
                    continue

            if not breadth_data:
                return {}

            # Calculate average A/D ratio
            avg_ad_ratio = sum(d['ad_ratio'] for d in breadth_data) / len(breadth_data)

            return {
                "latest_advances": breadth_data[0]['advances'] if breadth_data else 0,
                "latest_declines": breadth_data[0]['declines'] if breadth_data else 0,
                "latest_ad_ratio": breadth_data[0]['ad_ratio'] if breadth_data else 0,
                "avg_ad_ratio": avg_ad_ratio,
                "market_breadth": "Strong" if avg_ad_ratio > 1.5 else "Positive" if avg_ad_ratio > 1.0 else "Negative" if avg_ad_ratio < 1.0 else "Weak"
            }

        except Exception as e:
            logger.error(f"TWSE: Error in _fetch_market_breadth: {e}")
            return {}

    def _calculate_sentiment_indicators(self, institutional: Dict, market: Dict, breadth: Dict) -> Dict[str, Any]:
        """Calculate composite sentiment indicators"""
        indicators = {}

        # Institutional sentiment score
        if institutional:
            total_net = institutional.get('total_institutional_net', 0)
            # Normalize to -1 to 1 scale (assuming ±100M shares is strong signal)
            inst_score = max(-1, min(1, total_net / 100_000_000))
            indicators['institutional_score'] = inst_score

        # Market momentum score
        if market:
            trend = market.get('trend_5d_vs_10d', 0)
            momentum_score = max(-1, min(1, trend / 5))  # ±5% is strong
            indicators['momentum_score'] = momentum_score

        # Market breadth score
        if breadth:
            ad_ratio = breadth.get('avg_ad_ratio', 1)
            breadth_score = max(-1, min(1, (ad_ratio - 1) / 0.5))  # 0.5-1.5 range
            indicators['breadth_score'] = breadth_score

        # Composite sentiment
        if indicators:
            composite = sum(indicators.values()) / len(indicators)
            indicators['composite_sentiment'] = composite
            indicators['sentiment_signal'] = (
                "Strong Bullish" if composite > 0.5 else
                "Bullish" if composite > 0.2 else
                "Neutral" if composite > -0.2 else
                "Bearish" if composite > -0.5 else
                "Strong Bearish"
            )

            # Market Regime (based on composite sentiment)
            if composite > 0.3:
                indicators['market_regime'] = 'bullish'
            elif composite < -0.3:
                indicators['market_regime'] = 'bearish'
            else:
                indicators['market_regime'] = 'neutral'

        return indicators

    def _fetch_realtime_price(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Fetch real-time stock price from TWSE MIS API

        Returns live intraday prices (updated every 5 seconds during trading hours)
        """
        try:
            # Query MIS API for real-time data
            params = {
                "ex_ch": f"tse_{symbol}.tw",  # Try TSE first
                "json": "1",
                "delay": "0"
            }

            response = requests.get(self.mis_url, params=params, headers=self.headers, timeout=5)
            response.raise_for_status()

            data = response.json()

            # Check if we got valid data
            if data.get("rtcode") != "0000" or not data.get("msgArray"):
                logger.debug(f"TWSE MIS: Stock {symbol} not found or no data")
                return None

            # Extract stock data
            stock_data = data["msgArray"][0]

            # Helper to safely parse values
            def safe_float(value, default=0.0):
                if value in [None, "", "-", "---"]:
                    return default
                try:
                    return float(value)
                except (ValueError, TypeError):
                    return default

            # Parse MIS API fields: z=current, y=yesterday, h=high, l=low, o=open, v=volume
            current_price = safe_float(stock_data.get("z"))
            yesterday_close = safe_float(stock_data.get("y"))

            result = {
                "current_price": current_price,
                "opening_price": safe_float(stock_data.get("o")),
                "high_price": safe_float(stock_data.get("h")),
                "low_price": safe_float(stock_data.get("l")),
                "yesterday_close": yesterday_close,
                "change": current_price - yesterday_close if yesterday_close else 0,
                "change_percent": ((current_price - yesterday_close) / yesterday_close * 100) if yesterday_close else 0,
                "volume": int(stock_data.get("v", 0)),
                "trade_value": int(stock_data.get("tv", 0)),
                "timestamp": stock_data.get("t", ""),  # Trading time (HH:MM:SS)
                "date": stock_data.get("d", ""),  # Trading date
                "source": "TWSE MIS Real-time API"
            }

            logger.info(f"TWSE MIS: Fetched real-time price for {symbol}: NT${current_price} (as of {result['timestamp']})")
            return result

        except Exception as e:
            logger.warning(f"TWSE MIS: Failed to fetch real-time price for {symbol}: {e}")
            return None

    def _parse_number(self, value: Any) -> float:
        """Parse number from TWSE API (handles commas and Chinese chars)"""
        if value is None:
            return 0.0

        try:
            # Remove commas and convert to float
            if isinstance(value, (int, float)):
                return float(value)

            value_str = str(value).replace(',', '').replace('--', '').strip()
            return float(value_str) if value_str else 0.0
        except (ValueError, AttributeError):
            return 0.0

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """Format TWSE data for RAG"""
        documents = []

        if data.get('status') != 'ok':
            return documents

        # Document 0: Real-time Price (MOST IMPORTANT - ALWAYS FIRST)
        realtime = data.get('realtime_price')
        if realtime:
            current_price = realtime.get('current_price', 0)
            change = realtime.get('change', 0)
            change_pct = realtime.get('change_percent', 0)
            timestamp = realtime.get('timestamp', '')
            date = realtime.get('date', '')

            text = f"""REAL-TIME PRICE DATA for {symbol} (TWSE MIS API):

**CURRENT MARKET PRICE: NT${current_price:.2f}** (As of {date} {timestamp})

TODAY'S TRADING:
- Opening: NT${realtime.get('opening_price', 0):.2f}
- High: NT${realtime.get('high_price', 0):.2f}
- Low: NT${realtime.get('low_price', 0):.2f}
- Volume: {realtime.get('volume', 0):,} shares
- Trade Value: NT${realtime.get('trade_value', 0):,}

PRICE CHANGE:
- Change: NT${change:+.2f} ({change_pct:+.2f}%)
- Yesterday Close: NT${realtime.get('yesterday_close', 0):.2f}

**IMPORTANT: This is the authoritative current price. Use this price for all calculations and analysis.**
Data Source: TWSE MIS Real-time API (updates every 5 seconds during trading hours)"""

            documents.append({
                "text": text,
                "metadata": {
                    "symbol": symbol,
                    "type": "realtime_price",
                    "source": "twse_mis",
                    "data_provider": "twse",
                    "priority": "highest",  # Mark as highest priority
                    "timestamp": f"{date} {timestamp}"
                }
            })

        # Document 1: Institutional Trading Summary
        institutional = data.get('institutional_data', {})
        if institutional:
            text_parts = [f"Institutional Trading Activity for {symbol}:"]
            text_parts.append("")
            text_parts.append(f"Analysis Period: {institutional.get('period_days', 0)} trading days")
            text_parts.append("")

            foreign = institutional.get('foreign_investors_net', 0)
            trust = institutional.get('investment_trust_net', 0)
            dealer = institutional.get('dealers_net', 0)
            total = institutional.get('total_institutional_net', 0)

            text_parts.append(f"Net Buying/Selling (shares in thousands):")
            text_parts.append(f"  Foreign Investors: {foreign/1000:+,.0f}K ({self._net_direction(foreign)})")
            text_parts.append(f"  Investment Trust: {trust/1000:+,.0f}K ({self._net_direction(trust)})")
            text_parts.append(f"  Dealers: {dealer/1000:+,.0f}K ({self._net_direction(dealer)})")
            text_parts.append(f"  Total Institutional: {total/1000:+,.0f}K")
            text_parts.append("")
            text_parts.append(f"Recent 5-Day Net: {institutional.get('recent_5day_net', 0)/1000:+,.0f}K")
            text_parts.append(f"Overall Sentiment: {institutional.get('sentiment', 'N/A')}")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "institutional_trading",
                    "source": "twse",
                    "data_provider": "twse",
                    "institutional_net": total
                }
            })

        # Document 2: Market Context
        market = data.get('market_data', {})
        if market:
            text_parts = [f"Taiwan Market Context (TAIEX):"]
            text_parts.append("")
            text_parts.append(f"Latest TAIEX: {market.get('latest_close', 0):,.2f}")
            text_parts.append(f"Daily Change: {market.get('latest_change_pct', 0):+.2f}% ({market.get('market_direction', 'N/A')})")
            text_parts.append(f"5-Day vs 10-Day Trend: {market.get('trend_5d_vs_10d', 0):+.2f}%")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "market_index",
                    "source": "twse",
                    "data_provider": "twse"
                }
            })

        # Document 3: Market Breadth
        breadth = data.get('breadth_data', {})
        if breadth:
            text_parts = [f"Market Breadth Analysis:"]
            text_parts.append("")
            text_parts.append(f"Latest Session:")
            text_parts.append(f"  Advancing Stocks: {breadth.get('latest_advances', 0)}")
            text_parts.append(f"  Declining Stocks: {breadth.get('latest_declines', 0)}")
            text_parts.append(f"  Advance/Decline Ratio: {breadth.get('latest_ad_ratio', 0):.2f}")
            text_parts.append("")
            text_parts.append(f"Average A/D Ratio: {breadth.get('avg_ad_ratio', 0):.2f}")
            text_parts.append(f"Market Breadth: {breadth.get('market_breadth', 'N/A')}")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "market_breadth",
                    "source": "twse",
                    "data_provider": "twse"
                }
            })

        # Document 4: Composite Sentiment
        sentiment = data.get('sentiment_indicators', {})
        if sentiment:
            text_parts = [f"Market Sentiment Indicators for {symbol}:"]
            text_parts.append("")

            if 'institutional_score' in sentiment:
                text_parts.append(f"Institutional Sentiment: {sentiment['institutional_score']:+.2f}")
            if 'momentum_score' in sentiment:
                text_parts.append(f"Market Momentum: {sentiment['momentum_score']:+.2f}")
            if 'breadth_score' in sentiment:
                text_parts.append(f"Market Breadth: {sentiment['breadth_score']:+.2f}")

            text_parts.append("")
            text_parts.append(f"Composite Sentiment: {sentiment.get('composite_sentiment', 0):+.2f}")
            text_parts.append(f"Signal: {sentiment.get('sentiment_signal', 'N/A')}")

            if 'market_regime' in sentiment:
                text_parts.append(f"Market Regime: {sentiment['market_regime'].upper()}")

            text_parts.append("")
            text_parts.append("Scores range from -1 (very bearish) to +1 (very bullish)")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "sentiment_composite",
                    "source": "twse",
                    "data_provider": "twse",
                    "composite_sentiment": sentiment.get('composite_sentiment', 0)
                }
            })

        return documents

    def _net_direction(self, value: float) -> str:
        """Get direction string for net buying/selling"""
        if value > 0:
            return "Net Buying"
        elif value < 0:
            return "Net Selling"
        else:
            return "Neutral"

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "TWSEProvider",
            "version": "2.0.0",  # Updated - now includes real-time prices
            "data_source": "Taiwan Stock Exchange (TWSE) + TWSE MIS Real-time API",
            "capabilities": [
                "realtime_prices",  # NEW - highest priority
                "institutional_trading",
                "market_breadth",
                "market_index",
                "sentiment_indicators",
                "advance_decline_ratio"
            ],
            "indicators": [
                "Real-time Current Price (updated every 5 seconds)",
                "Foreign Investors Net",
                "Investment Trust Net",
                "Dealers Net",
                "TAIEX Performance",
                "Advance/Decline Ratio",
                "Composite Sentiment Score"
            ],
            "requires_api_key": False,
            "rate_limit": "Self-regulated (0.3s between requests)",
            "cache_duration": "1 hour"
        }
