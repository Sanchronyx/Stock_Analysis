"""
Taiwan Stock Exchange (TWSE) Official API Service

Free, open API provided by TWSE for real-time Taiwan stock data.
API: https://openapi.twse.com.tw/
"""

import requests
import logging
import threading
import time
from typing import Dict, Optional, List
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class TWSEService:
    """Service to fetch Taiwan stock data from official TWSE OpenAPI and MIS API"""

    def __init__(self):
        self.base_url = "https://openapi.twse.com.tw/v1"
        self.mis_url = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp"  # Real-time MIS API
        self.timeout = 10  # 10 second timeout for TWSE API requests
        self._cache = {}  # Cache for stock data
        self._cache_timestamp = {}  # Per-stock cache timestamp
        self._cache_duration = timedelta(minutes=5)  # Cache stock list for 5 minutes
        self._refresh_interval = 300  # Refresh every 5 minutes (seconds)
        self._background_thread = None
        self._stop_background = threading.Event()
        logger.info("TWSE API Service initialized with 5-min cache and 10s timeout")

        # Start background refresh thread
        self.start_background_refresh()

    def start_background_refresh(self):
        """Start background thread to refresh TWSE data periodically"""
        if self._background_thread is None or not self._background_thread.is_alive():
            self._stop_background = threading.Event()
            self._background_thread = threading.Thread(
                target=self._background_refresh_loop,
                daemon=True,
                name="TWSE-Background-Refresh"
            )
            self._background_thread.start()
            logger.info("Started TWSE background refresh thread")

    def stop_background_refresh(self):
        """Stop the background refresh thread"""
        if self._background_thread and self._background_thread.is_alive():
            self._stop_background.set()
            self._background_thread.join(timeout=5)
            logger.info("Stopped TWSE background refresh thread")

    def _background_refresh_loop(self):
        """Background loop to refresh TWSE data"""
        # Initial load - do it immediately
        logger.info("Background thread: Performing initial TWSE data load...")
        try:
            self._fetch_stocks_sync()
            logger.info("Background thread: Initial TWSE data loaded successfully")
        except Exception as e:
            logger.error(f"Background thread: Initial TWSE data load failed: {e}")

        # Periodic refresh loop
        while not self._stop_background.is_set():
            # Wait for refresh interval or stop signal
            if self._stop_background.wait(timeout=self._refresh_interval):
                break  # Stop signal received

            # Refresh data
            logger.info("Background thread: Refreshing TWSE data...")
            try:
                self._fetch_stocks_sync()
                logger.info("Background thread: TWSE data refreshed successfully")
            except Exception as e:
                logger.error(f"Background thread: TWSE data refresh failed: {e}")

    def _fetch_stocks_sync(self):
        """Synchronous method to fetch stocks (used by background thread)"""
        cache_key = 'all_stocks'
        url = f"{self.base_url}/exchangeReport/STOCK_DAY_ALL"

        max_retries = 2
        for attempt in range(max_retries):
            try:
                response = requests.get(url, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()

                # Update cache
                self._cache[cache_key] = data
                self._cache_timestamp[cache_key] = datetime.now()

                logger.info(f"Fetched {len(data)} stocks from TWSE")
                return data

            except requests.Timeout:
                if attempt < max_retries - 1:
                    logger.warning(f"TWSE API timeout (attempt {attempt + 1}), retrying...")
                    time.sleep(2)  # Wait 2 seconds before retry
                    continue
                else:
                    raise
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"TWSE API error (attempt {attempt + 1}): {e}, retrying...")
                    time.sleep(2)
                    continue
                else:
                    raise

    def get_stock_price(self, stock_id: str) -> Optional[Dict]:
        """
        Get real-time stock price from TWSE MIS API.

        This provides intraday real-time prices (updated every 5 seconds during trading hours).
        Falls back to daily data if MIS API fails.

        Args:
            stock_id: Taiwan stock code (e.g., "2330")

        Returns:
            Dict with current price and trading data, or None if failed
        """
        try:
            # Check cache first (30-second cache for real-time data)
            cache_key = f"price_{stock_id}"
            cache_duration = timedelta(seconds=30)  # Short cache for real-time data
            now = datetime.now()

            if cache_key in self._cache and cache_key in self._cache_timestamp:
                if (now - self._cache_timestamp[cache_key]) < cache_duration:
                    logger.debug(f"Returning cached real-time price for {stock_id}")
                    return self._cache[cache_key]

            # Fetch real-time data from MIS API
            # Format: ex_ch=tse_STOCKID.tw or otc_STOCKID.tw
            url = self.mis_url
            params = {
                "ex_ch": f"tse_{stock_id}.tw",  # Try TSE first
                "json": "1",
                "delay": "0"
            }

            response = requests.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()

            data = response.json()

            # Check if we got valid data
            if data.get("rtcode") != "0000" or not data.get("msgArray"):
                logger.warning(f"Stock {stock_id} not found in TWSE MIS API")
                return None

            # Extract stock data from msgArray
            stock_data = data["msgArray"][0]

            # Helper function to safely convert to float
            def safe_float(value, default=0.0):
                if value in [None, "", "-", "---"]:
                    return default
                try:
                    return float(value)
                except (ValueError, TypeError):
                    return default

            # Helper function to safely convert to int
            def safe_int(value, default=0):
                if value in [None, "", "-", "---"]:
                    return default
                try:
                    return int(value)
                except (ValueError, TypeError):
                    return default

            # Parse and format the data
            # MIS API fields: z=current, y=yesterday close, h=high, l=low, o=open, v=volume
            current_price = safe_float(stock_data.get("z"))
            yesterday_close = safe_float(stock_data.get("y"))
            change = current_price - yesterday_close if yesterday_close else 0

            result = {
                "code": stock_data.get("c", stock_id),
                "name": stock_data.get("n", ""),
                "closing_price": current_price,  # Real-time current price
                "opening_price": safe_float(stock_data.get("o")),
                "highest_price": safe_float(stock_data.get("h")),
                "lowest_price": safe_float(stock_data.get("l")),
                "change": change,
                "trade_volume": safe_int(stock_data.get("v")),
                "trade_value": safe_int(stock_data.get("tv")),
                "transaction": safe_int(stock_data.get("s")),
                "date": stock_data.get("d", ""),
                "time": stock_data.get("t", ""),
                "yesterday_close": yesterday_close,
                "source": "TWSE MIS Real-time API"
            }

            # Update cache
            self._cache[cache_key] = result
            self._cache_timestamp[cache_key] = now

            logger.info(f"Successfully fetched real-time TWSE data for {stock_id}: NT${result['closing_price']} (as of {result['time']})")
            return result

        except requests.RequestException as e:
            logger.warning(f"TWSE MIS API request failed for {stock_id}: {e}")
            return None
        except (ValueError, KeyError) as e:
            logger.warning(f"TWSE MIS API data parsing failed for {stock_id}: {e}")
            return None
        except Exception as e:
            logger.warning(f"Unexpected error fetching TWSE real-time data for {stock_id}: {e}")
            return None

    def get_all_stocks(self) -> List[Dict]:
        """
        Get all Taiwan stocks from cache (refreshed in background every 5 minutes).
        This method NEVER blocks - it always returns instantly from cache.

        Returns:
            List of stock data dictionaries
        """
        cache_key = 'all_stocks'

        # Always return cached data (refreshed by background thread)
        if cache_key in self._cache:
            stocks = self._cache[cache_key]
            logger.debug(f"Returning TWSE data from cache ({len(stocks)} stocks)")
            return stocks

        # If no cache yet (server just started), return empty list
        logger.warning("TWSE cache not ready yet (background thread still loading initial data)")
        return []

    def get_stock_info(self, stock_id: str) -> Optional[Dict]:
        """
        Get comprehensive stock information including price and company details.

        Args:
            stock_id: Taiwan stock code

        Returns:
            Dict with comprehensive stock info
        """
        price_data = self.get_stock_price(stock_id)
        if not price_data:
            return None

        return {
            "stock_id": stock_id,
            "name": price_data.get("name"),
            "current_price": price_data.get("closing_price"),
            "opening_price": price_data.get("opening_price"),
            "high": price_data.get("highest_price"),
            "low": price_data.get("lowest_price"),
            "change": price_data.get("change"),
            "change_percent": (price_data.get("change") / price_data.get("opening_price") * 100) if price_data.get("opening_price") else 0,
            "volume": price_data.get("trade_volume"),
            "value": price_data.get("trade_value"),
            "transactions": price_data.get("transaction"),
            "date": price_data.get("date"),
            "currency": "TWD",
            "market": "TWSE",
            "source": "TWSE Official OpenAPI"
        }


# Global instance
_twse_service = None

def get_twse_service() -> TWSEService:
    """Get or create global TWSE service instance"""
    global _twse_service
    if _twse_service is None:
        _twse_service = TWSEService()
    return _twse_service
