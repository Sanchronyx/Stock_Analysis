"""
FRED (Federal Reserve Economic Data) Provider

Provides macroeconomic indicators critical for stock prediction:
- Taiwan interest rates (policy rate, interbank rates)
- Taiwan GDP growth and economic indicators
- US Federal Funds Rate (for global context)
- Exchange rates (TWD/USD)
- Inflation data

"""

from typing import Dict, Any, List, Optional
import os
import requests
from datetime import datetime, timedelta
import logging

from .base_provider import BaseDataProvider

logger = logging.getLogger(__name__)


class FREDProvider(BaseDataProvider):
    """FRED provider for macroeconomic data"""

    # FRED series IDs for Taiwan and global economic indicators
    SERIES_CONFIG = {
        # Taiwan Economic Indicators
        "taiwan_policy_rate": "IRSTCI01TWM156N",  # Taiwan Policy Rate
        "taiwan_gdp_growth": "NYGDPPCAPKDTWN",    # Taiwan GDP per capita
        "taiwan_cpi": "CPALTT01TWM661N",          # Taiwan CPI (inflation)
        "taiwan_unemployment": "LRUNTTTTTWM156S", # Taiwan Unemployment Rate

        # US Indicators (for global context)
        "us_federal_funds": "DFF",                # US Federal Funds Rate
        "us_10y_treasury": "DGS10",               # US 10-Year Treasury Yield

        # Exchange Rates
        "twd_usd": "DEXTUSD",                     # TWD/USD Exchange Rate (note: inverted USD/TWD)

        # Global Risk Indicators
        "vix": "VIXCLS",                          # VIX - Market Volatility Index
    }

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.api_key = os.getenv('FRED_API_KEY')
        self.base_url = "https://api.stlouisfed.org/fred/series/observations"

        # Allow custom series configuration
        if config and 'custom_series' in config:
            self.SERIES_CONFIG.update(config['custom_series'])

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch macroeconomic data from FRED

        Args:
            symbol: Stock symbol (used for context, macro data is global)
            **kwargs: Additional parameters
                - lookback_days: Number of days to fetch (default: 90)
                - series: Specific series to fetch (default: all)

        Returns:
            Dictionary with macro indicators
        """
        if not self.api_key:
            logger.warning("FRED: API key not found")
            return {"status": "no_api_key"}

        try:
            lookback_days = kwargs.get('lookback_days', 90)
            # Use 2 days before current date to avoid requesting future data
            # (market may not be open yet, especially early morning)
            end_date = datetime.now() - timedelta(days=2)
            start_date = end_date - timedelta(days=lookback_days)

            data = {
                "status": "ok",
                "indicators": {},
                "metadata": {
                    "start_date": start_date.strftime("%Y-%m-%d"),
                    "end_date": end_date.strftime("%Y-%m-%d"),
                    "symbol_context": symbol
                }
            }

            # Fetch each indicator
            series_to_fetch = kwargs.get('series', self.SERIES_CONFIG.keys())

            for indicator_name in series_to_fetch:
                if indicator_name not in self.SERIES_CONFIG:
                    logger.warning(f"FRED: Unknown series '{indicator_name}'")
                    continue

                series_id = self.SERIES_CONFIG[indicator_name]

                try:
                    series_data = self._fetch_series(
                        series_id,
                        start_date.strftime("%Y-%m-%d"),
                        end_date.strftime("%Y-%m-%d")
                    )

                    if series_data:
                        data["indicators"][indicator_name] = series_data
                        logger.info(f"FRED: Fetched {indicator_name} ({len(series_data.get('observations', []))} observations)")
                    else:
                        logger.warning(f"FRED: No data for {indicator_name}")

                except Exception as e:
                    logger.error(f"FRED: Error fetching {indicator_name}: {e}")
                    data["indicators"][indicator_name] = {
                        "error": str(e),
                        "series_id": series_id
                    }

            return data

        except Exception as e:
            logger.error(f"FRED: Error in fetch_data: {e}")
            raise

    def _fetch_series(self, series_id: str, start_date: str, end_date: str) -> Dict[str, Any]:
        """Fetch a specific FRED series"""
        params = {
            'series_id': series_id,
            'api_key': self.api_key,
            'file_type': 'json',
            'observation_start': start_date,
            'observation_end': end_date,
            'sort_order': 'desc'  # Most recent first
        }

        try:
            response = requests.get(self.base_url, params=params, timeout=20)

            # Handle 400 errors gracefully (series might not exist or be discontinued)
            if response.status_code == 400:
                return {}

            response.raise_for_status()

            json_data = response.json()

            if 'observations' not in json_data:
                return {}

            observations = json_data['observations']

            # Filter out non-numeric values (marked as '.')
            valid_obs = [
                obs for obs in observations
                if obs.get('value') and obs['value'] != '.'
            ]

            if not valid_obs:
                return {}

            # Get latest value and calculate change
            latest = valid_obs[0]
            latest_value = float(latest['value'])

            # Calculate period-over-period change if we have enough data
            change_pct = None
            if len(valid_obs) >= 2:
                previous_value = float(valid_obs[1]['value'])
                if previous_value != 0:
                    change_pct = ((latest_value - previous_value) / previous_value) * 100

            # Calculate trend (average change over recent observations)
            trend = None
            if len(valid_obs) >= 5:
                recent_values = [float(obs['value']) for obs in valid_obs[:5]]
                # Simple linear trend: positive if increasing, negative if decreasing
                trend = sum(recent_values[i] - recent_values[i+1] for i in range(len(recent_values)-1))

            return {
                "series_id": series_id,
                "latest_value": latest_value,
                "latest_date": latest['date'],
                "change_pct": change_pct,
                "trend": trend,
                "observations": valid_obs[:10],  # Keep last 10 observations
                "total_observations": len(valid_obs)
            }

        except requests.exceptions.RequestException as e:
            # Silently skip failed requests (series might not exist or be discontinued)
            logger.debug(f"FRED: HTTP error fetching {series_id}: {e}")
            return {}
        except (KeyError, ValueError, IndexError) as e:
            logger.debug(f"FRED: Data parsing error for {series_id}: {e}")
            return {}

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """Format FRED macro data for RAG"""
        documents = []

        if data.get('status') != 'ok':
            return documents

        indicators = data.get('indicators', {})

        # Document 1: Taiwan Economic Overview
        taiwan_indicators = {
            k: v for k, v in indicators.items()
            if k.startswith('taiwan_') and 'error' not in v
        }

        if taiwan_indicators:
            text_parts = [f"Taiwan Macroeconomic Indicators (for context on {symbol}):"]
            text_parts.append("")

            for name, indicator_data in taiwan_indicators.items():
                display_name = name.replace('taiwan_', '').replace('_', ' ').title()
                latest_val = indicator_data.get('latest_value')
                latest_date = indicator_data.get('latest_date')
                change_pct = indicator_data.get('change_pct')

                if latest_val is not None:
                    text_parts.append(f"{display_name}: {latest_val:.2f} (as of {latest_date})")
                    if change_pct is not None:
                        change_dir = "↑" if change_pct > 0 else "↓" if change_pct < 0 else "→"
                        text_parts.append(f"  Change: {change_dir} {abs(change_pct):.2f}%")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "macro_taiwan",
                    "source": "fred",
                    "data_provider": "fred"
                }
            })

        # Document 2: US/Global Economic Context
        us_indicators = {
            k: v for k, v in indicators.items()
            if k.startswith('us_') and 'error' not in v
        }

        if us_indicators:
            text_parts = [f"Global Economic Context (US Indicators):"]
            text_parts.append("")

            for name, indicator_data in us_indicators.items():
                display_name = name.replace('us_', '').replace('_', ' ').title()
                latest_val = indicator_data.get('latest_value')
                latest_date = indicator_data.get('latest_date')
                trend = indicator_data.get('trend')

                if latest_val is not None:
                    text_parts.append(f"{display_name}: {latest_val:.2f}% (as of {latest_date})")
                    if trend is not None:
                        trend_dir = "Rising" if trend > 0 else "Falling" if trend < 0 else "Stable"
                        text_parts.append(f"  Trend: {trend_dir}")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "macro_global",
                    "source": "fred",
                    "data_provider": "fred"
                }
            })

        # Document 3: Exchange Rate & Risk
        forex_risk = {}
        for key in ['twd_usd', 'vix']:
            if key in indicators and 'error' not in indicators[key]:
                forex_risk[key] = indicators[key]

        if forex_risk:
            text_parts = [f"Currency & Market Risk Indicators:"]
            text_parts.append("")

            if 'twd_usd' in forex_risk:
                twd_data = forex_risk['twd_usd']
                # Note: FRED provides USD/TWD (inverse)
                rate = twd_data.get('latest_value')
                change = twd_data.get('change_pct')
                if rate:
                    text_parts.append(f"USD/TWD Exchange Rate: {rate:.4f}")
                    if change is not None:
                        strength = "strengthening" if change < 0 else "weakening" if change > 0 else "stable"
                        text_parts.append(f"  TWD is {strength} ({abs(change):.2f}% change)")

                        # Impact on Taiwan stocks
                        if change > 2:  # TWD weakening > 2%
                            text_parts.append(f"  IMPACT: Strong TWD weakness benefits Taiwan exporters (TSMC, Hon Hai)")
                        elif change > 0.5:
                            text_parts.append(f"  IMPACT: Moderate TWD weakness supports export-oriented stocks")
                        elif change < -2:  # TWD strengthening > 2%
                            text_parts.append(f"  IMPACT: Strong TWD strength pressures Taiwan exporters")
                        elif change < -0.5:
                            text_parts.append(f"  IMPACT: Moderate TWD strength may reduce export competitiveness")

            if 'vix' in forex_risk:
                vix_data = forex_risk['vix']
                vix_val = vix_data.get('latest_value')
                if vix_val:
                    vix_level = "Very High" if vix_val > 30 else "High" if vix_val > 20 else "Moderate" if vix_val > 15 else "Low"
                    text_parts.append(f"VIX (Market Volatility): {vix_val:.2f} - {vix_level} fear")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "macro_forex_risk",
                    "source": "fred",
                    "data_provider": "fred"
                }
            })

        # Document 4: Economic Summary & Implications
        if indicators:
            text_parts = [f"Macroeconomic Summary for {symbol} Investment Context:"]
            text_parts.append("")

            # Assess interest rate environment
            taiwan_rate = indicators.get('taiwan_policy_rate', {}).get('latest_value')
            us_rate = indicators.get('us_federal_funds', {}).get('latest_value')

            if taiwan_rate is not None and us_rate is not None:
                rate_diff = taiwan_rate - us_rate
                text_parts.append(f"Interest Rate Environment:")
                text_parts.append(f"  Taiwan: {taiwan_rate:.2f}% | US: {us_rate:.2f}%")
                if rate_diff > 1:
                    text_parts.append(f"  Taiwan rates {rate_diff:.2f}pp higher → May support TWD")
                elif rate_diff < -1:
                    text_parts.append(f"  US rates {abs(rate_diff):.2f}pp higher → Pressure on TWD")

            # Economic growth context
            gdp_data = indicators.get('taiwan_gdp_growth', {})
            if gdp_data.get('change_pct'):
                gdp_change = gdp_data['change_pct']
                text_parts.append("")
                text_parts.append(f"Economic Growth:")
                growth_status = "accelerating" if gdp_change > 0 else "slowing"
                text_parts.append(f"  Taiwan GDP is {growth_status} ({abs(gdp_change):.2f}% change)")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "macro_summary",
                    "source": "fred",
                    "data_provider": "fred"
                }
            })

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "FREDProvider",
            "version": "1.0.0",
            "data_source": "Federal Reserve Economic Data (FRED)",
            "capabilities": [
                "macroeconomic_indicators",
                "interest_rates",
                "gdp_growth",
                "inflation_data",
                "exchange_rates",
                "market_volatility"
            ],
            "indicators": list(self.SERIES_CONFIG.keys()),
            "requires_api_key": True,
            "rate_limit": "Unlimited (free tier)",
            "cache_duration": "24 hours (macro data updates slowly)"
        }
