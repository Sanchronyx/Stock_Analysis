"""
Data Provider Session - Request-scoped caching for data providers.

This module implements a session pattern that prevents duplicate API calls
within a single request. When a stock detail page is loaded, all data providers
are called once and cached in the session. Subsequent calls to the same providers
within that request read from the session cache instead of making new API calls.

Benefits:
- Eliminates duplicate API calls (saves quota and reduces latency)
- Ensures consistent data across all components in a single request
- Simple to use with context manager pattern
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class DataProviderSession:
    """
    Request-scoped session for caching data provider results.

    This prevents duplicate API calls within a single HTTP request by caching
    the results of data provider calls. All components (endpoint, AI Agent, RAG)
    can read from this shared cache.

    Usage:
        session = DataProviderSession(stock_symbol="2330")

        # First call fetches from API
        yf_data = session.get_or_fetch("yfinance", fetch_func)

        # Second call returns cached data (no API call)
        yf_data_again = session.get_or_fetch("yfinance", fetch_func)
    """

    def __init__(self, stock_symbol: str):
        """
        Initialize a new data provider session for a stock.

        Args:
            stock_symbol: Stock symbol (e.g., "2330", "AAPL")
        """
        self.stock_symbol = stock_symbol
        self._cache: Dict[str, Any] = {}
        self._fetch_times: Dict[str, float] = {}
        self._created_at = datetime.now()
        logger.info(f"Created DataProviderSession for {stock_symbol}")

    def get_or_fetch(self, provider_name: str, fetch_func: callable) -> Any:
        """
        Get data from cache or fetch if not cached.

        Args:
            provider_name: Name of the data provider (e.g., "yfinance", "news_api")
            fetch_func: Function to call if data not in cache (should be callable with no args)

        Returns:
            Data from cache or freshly fetched
        """
        # Check cache first
        if provider_name in self._cache:
            logger.debug(f"[Session] Cache HIT for {provider_name} (stock: {self.stock_symbol})")
            return self._cache[provider_name]

        # Cache miss - fetch data
        logger.info(f"[Session] Cache MISS for {provider_name} (stock: {self.stock_symbol}) - fetching...")
        start_time = datetime.now()

        try:
            data = fetch_func()

            # Store in cache
            self._cache[provider_name] = data
            fetch_time = (datetime.now() - start_time).total_seconds()
            self._fetch_times[provider_name] = fetch_time

            logger.info(f"[Session] Fetched {provider_name} in {fetch_time:.2f}s (cached for this request)")
            return data

        except Exception as e:
            logger.error(f"[Session] Error fetching {provider_name}: {e}")
            # Cache the error so we don't retry within same request
            self._cache[provider_name] = {"error": str(e)}
            return {"error": str(e)}

    def set(self, provider_name: str, data: Any) -> None:
        """
        Manually set data in the session cache.

        Args:
            provider_name: Name of the data provider
            data: Data to cache
        """
        self._cache[provider_name] = data
        logger.debug(f"[Session] Manually set {provider_name} in cache")

    def get(self, provider_name: str, default: Any = None) -> Any:
        """
        Get data from cache without fetching.

        Args:
            provider_name: Name of the data provider
            default: Default value if not in cache

        Returns:
            Cached data or default
        """
        return self._cache.get(provider_name, default)

    def has(self, provider_name: str) -> bool:
        """
        Check if provider data is in cache.

        Args:
            provider_name: Name of the data provider

        Returns:
            True if data is cached
        """
        return provider_name in self._cache

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about this session.

        Returns:
            Dict with cache stats
        """
        age = (datetime.now() - self._created_at).total_seconds()
        return {
            "stock_symbol": self.stock_symbol,
            "cached_providers": list(self._cache.keys()),
            "cache_size": len(self._cache),
            "total_fetch_time": sum(self._fetch_times.values()),
            "fetch_times": self._fetch_times,
            "session_age_seconds": age
        }

    def clear(self) -> None:
        """Clear all cached data in this session."""
        provider_count = len(self._cache)
        self._cache.clear()
        self._fetch_times.clear()
        logger.info(f"[Session] Cleared {provider_count} cached providers")


# Global session storage (for debugging/monitoring)
_active_sessions: Dict[str, DataProviderSession] = {}


def create_session(stock_symbol: str) -> DataProviderSession:
    """
    Create a new data provider session.

    Args:
        stock_symbol: Stock symbol

    Returns:
        New DataProviderSession
    """
    session = DataProviderSession(stock_symbol)
    _active_sessions[stock_symbol] = session
    return session


def get_active_sessions() -> Dict[str, DataProviderSession]:
    """
    Get all active sessions (for monitoring).

    Returns:
        Dict mapping stock symbols to sessions
    """
    return _active_sessions.copy()


def cleanup_old_sessions(max_age_seconds: int = 300) -> int:
    """
    Clean up sessions older than max_age_seconds.

    Args:
        max_age_seconds: Maximum age in seconds (default: 5 minutes)

    Returns:
        Number of sessions cleaned up
    """
    now = datetime.now()
    to_remove = []

    for symbol, session in _active_sessions.items():
        age = (now - session._created_at).total_seconds()
        if age > max_age_seconds:
            to_remove.append(symbol)

    for symbol in to_remove:
        del _active_sessions[symbol]

    if to_remove:
        logger.info(f"Cleaned up {len(to_remove)} old sessions")

    return len(to_remove)
