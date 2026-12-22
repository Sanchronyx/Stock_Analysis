"""
Yahoo Finance Data Provider - Financial Ratios Only

Provides ONLY financial ratios from Yahoo Finance (1 API call per stock):
- Uses stock.get_info() method (updated yfinance API)
- P/E Ratio, Forward P/E
- Price to Book
- Debt to Equity
- Return on Equity (ROE)
- Revenue Growth, Earnings Growth
- Dividend Yield
- Market Cap
- 52-week high/low

IMPORTANT: Does NOT provide current price or volume
Real-time prices: TWSE MIS API provider (ONLY source for current prices)
Technical indicators: FinMind provider
Historical price data: FinMind provider
News: Not fetched (to minimize API calls and rate limits)
"""

import yfinance as yf
from typing import List, Dict, Any
import time
import random
import threading
import logging

from .base_provider import BaseDataProvider

logger = logging.getLogger(__name__)

# Global rate limiting and caching
_last_request_time = 0
_request_lock = threading.Lock()
_min_delay_between_requests = 20.0  # 20 seconds between requests (Yahoo is VERY strict!)
_cache = {}
_cache_lock = threading.Lock()
_cache_duration = 3600  # 60 minutes cache (increased to reduce API calls)
_max_retries = 1  # No retries - fail fast to avoid slowing down the system


class YahooFinanceFetcher:
    """Fetch financial ratios from Yahoo Finance via single stock.get_info() API call"""

    def __init__(self):
        pass

    def get_stock_info(self, symbol: str) -> Dict[str, Any]:
        """
        Fetch financial ratios from Yahoo Finance (1 API call)

        Args:
            symbol: Stock symbol (e.g., '2330' for Taiwan stocks -> '2330.TW')

        Returns:
            Dictionary with info (financial ratios only)
        """
        global _last_request_time

        # Check cache first
        cache_key = f"stock_info_{symbol}"
        with _cache_lock:
            if cache_key in _cache:
                cached_data, timestamp = _cache[cache_key]
                if time.time() - timestamp < _cache_duration:
                    logger.info(f"Returning cached data for {symbol}")
                    return cached_data

        # Rate limiting - Yahoo Finance is very strict!
        with _request_lock:
            current_time = time.time()
            time_since_last = current_time - _last_request_time

            if time_since_last < _min_delay_between_requests:
                sleep_time = _min_delay_between_requests - time_since_last + random.uniform(1.0, 3.0)
                logger.info(f"Rate limiting: sleeping {sleep_time:.1f}s before Yahoo request for {symbol}")
                time.sleep(sleep_time)

            _last_request_time = time.time()

        # Add .TW suffix for Taiwan stocks
        yf_symbol = f"{symbol}.TW" if symbol.isdigit() and len(symbol) == 4 else symbol

        # Single attempt - fail fast if it doesn't work
        info = {}
        try:
            stock = yf.Ticker(yf_symbol)
            # ONLY fetch stock.get_info() (1 API call for financial ratios)
            # NO news, NO historical data, NO technical indicators
            info = stock.get_info() or {}
            logger.info(f"YFinance: Fetched financial ratios for {symbol} (1 API call)")
        except Exception as e:
            # Log and continue - don't slow down the system with retries
            logger.warning(f"YFinance: Failed to fetch info for {symbol}: {e}")
            logger.info(f"YFinance: Continuing without Yahoo data (other providers will be used)")

        # Skip news entirely - reduces API calls and rate limit issues
        # Skip historical data - FinMind provides this
        # Skip technical indicators - FinMind calculates these

        try:
            result = {
                "symbol": symbol,
                "info": info,
                "news": [],  # Not fetched
                "technical_indicators": {},
                "short_term_analysis": {},
                "volume_analysis": {},
                "risk_metrics": {},
                "benchmark_analysis": {},
                "historical_data": {"3_months": [], "recent_trend": []}
            }

            # Cache the result (even if info is empty from rate limit)
            with _cache_lock:
                _cache[cache_key] = (result, time.time())

            return result

        except Exception as e:
            logger.error(f"Error fetching Yahoo Finance data for {symbol}: {e}")
            # Return empty result on error
            return {
                "symbol": symbol,
                "info": {},
                "news": [],
                "technical_indicators": {},
                "short_term_analysis": {},
                "volume_analysis": {},
                "risk_metrics": {},
                "benchmark_analysis": {},
                "historical_data": {"3_months": [], "recent_trend": []}
            }

    def format_stock_data_for_rag(self, symbol: str) -> List[Dict[str, Any]]:
        """
        Format Yahoo Finance data into RAG documents

        Returns:
            List of documents (financial ratios only - 1 document)
        """
        stock_data = self.get_stock_info(symbol)
        documents = []

        if not stock_data:
            return documents

        info = stock_data.get('info') or {}

        # Financial ratios document (ONLY ratios from stock.get_info())
        financial_text = self._create_financial_text(symbol, info)
        if financial_text:
            documents.append({
                "text": financial_text,
                "metadata": {
                    "symbol": symbol,
                    "type": "financial_ratios",
                    "source": "yahoo_finance"
                }
            })

        # NO news documents - not fetched to minimize API calls

        return documents

    def _create_financial_text(self, symbol: str, info: Dict) -> str:
        """Create financial ratios text from stock info"""
        if not info:
            logger.debug(f"YFinance: No info data available for {symbol} - cannot create financial text")
            return ""

        text_parts = [f"Financial Ratios for {symbol} (Yahoo Finance):"]

        # IMPORTANT: Removed "previousClose" and "regularMarketPrice" - use TWSE MIS API for real-time prices
        financial_fields = [
            ("fiftyTwoWeekLow", "52 Week Low"),
            ("fiftyTwoWeekHigh", "52 Week High"),
            ("marketCap", "Market Cap"),
            ("trailingPE", "P/E Ratio"),
            ("forwardPE", "Forward P/E"),
            ("priceToBook", "Price to Book"),
            ("debtToEquity", "Debt to Equity"),
            ("returnOnEquity", "Return on Equity"),
            ("revenueGrowth", "Revenue Growth"),
            ("earningsGrowth", "Earnings Growth"),
            ("dividendYield", "Dividend Yield"),
            ("profitMargins", "Profit Margin"),
            ("operatingMargins", "Operating Margin")
        ]

        for field, label in financial_fields:
            if field in info and info[field] is not None:
                text_parts.append(f"{label}: {info[field]}")

        return "\n".join(text_parts) if len(text_parts) > 1 else ""


class YFinanceProvider(BaseDataProvider):
    """
    Yahoo Finance data provider - Financial Ratios Only (1 API call)

    Only fetches stock.get_info() for financial ratios.
    Technical analysis: FinMind provider
    News: Not fetched (to minimize rate limits)
    """

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.fetcher = YahooFinanceFetcher()
        logger.info("YFinance: Initialized (financial ratios only, 1 API call per stock)")

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch financial ratios from Yahoo Finance (1 API call)

        Args:
            symbol: Stock symbol (e.g., '2330' for Taiwan, 'AAPL' for US)
            **kwargs: Additional parameters

        Returns:
            Dictionary with financial ratios from stock.get_info()
        """
        try:
            data = self.fetcher.get_stock_info(symbol)

            if not data or not data.get('info'):
                logger.debug(f"YFinance: No data returned for {symbol} (likely rate limited)")
                return data or {}

            logger.debug(f"YFinance: Successfully fetched data for {symbol}")
            return data

        except Exception as e:
            logger.error(f"YFinance: Error fetching data for {symbol}: {e}")
            raise

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """
        Format Yahoo Finance data into RAG documents

        Args:
            data: Raw data from fetch_data()
            symbol: Stock symbol

        Returns:
            List of documents (1 document with financial ratios)
        """
        if not data:
            return []

        # Use fetcher's format method
        documents = self.fetcher.format_stock_data_for_rag(symbol)

        # Add provider metadata
        for doc in documents:
            if 'metadata' not in doc:
                doc['metadata'] = {}
            doc['metadata']['data_provider'] = 'yfinance'
            doc['metadata']['provider_version'] = self.get_metadata()['version']

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "YFinanceProvider",
            "version": "5.0.0",  # Updated - financial ratios only, 1 API call
            "data_source": "Yahoo Finance (stock.get_info() only)",
            "capabilities": [
                "financial_ratios"
            ],
            "metrics": [
                "P/E Ratio",
                "Forward P/E",
                "Price to Book",
                "Debt to Equity",
                "Return on Equity",
                "Revenue Growth",
                "Earnings Growth",
                "Dividend Yield",
                "Market Cap",
                "52-week High/Low"
            ],
            "excluded_metrics": [
                "Current Price (use TWSE MIS API)",
                "Volume (use TWSE MIS API)",
                "Previous Close (use TWSE MIS API)"
            ],
            "api_calls": "1 per stock (stock.get_info() only)",
            "not_included": "News (not fetched), Technical indicators (FinMind), Historical data (FinMind)",
            "note": "Minimal API usage to avoid Yahoo Finance rate limits",
            "update_frequency": "Real-time (with aggressive rate limiting)",
            "rate_limit": "15-18 seconds between requests",
            "cache_duration": "30 minutes"
        }
