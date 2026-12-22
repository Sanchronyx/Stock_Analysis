"""
Base Data Provider Interface

All data providers must implement this interface for consistency
and modularity in the RAG system.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from dataclasses import dataclass
from enum import Enum
import time
import logging

if TYPE_CHECKING:
    from ..data_provider_session import DataProviderSession

logger = logging.getLogger(__name__)


class ProviderStatus(Enum):
    """Status of provider execution"""
    SUCCESS = "success"
    PARTIAL = "partial"  # Some data retrieved but not all
    FAILED = "failed"
    CACHED = "cached"


@dataclass
class ProviderResult:
    """
    Standardized result from a data provider

    Attributes:
        provider_name: Name of the provider
        status: Execution status
        data: Raw data from the provider
        documents: Formatted documents for RAG
        metadata: Additional metadata about the data
        error: Error message if status is FAILED
        execution_time: Time taken to fetch data (seconds)
        cached: Whether result was from cache
    """
    provider_name: str
    status: ProviderStatus
    data: Optional[Dict[str, Any]] = None
    documents: Optional[List[Dict[str, Any]]] = None
    metadata: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: float = 0.0
    cached: bool = False

    def is_success(self) -> bool:
        """Check if provider execution was successful"""
        return self.status in [ProviderStatus.SUCCESS, ProviderStatus.PARTIAL, ProviderStatus.CACHED]

    def has_data(self) -> bool:
        """Check if provider returned any data"""
        return self.documents is not None and len(self.documents) > 0


class BaseDataProvider(ABC):
    """
    Abstract base class for all data providers.

    All providers must implement:
    - fetch_data(): Retrieve raw data
    - format_for_rag(): Convert raw data to RAG-ready documents
    - get_metadata(): Return provider information
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the data provider

        Args:
            config: Provider-specific configuration
        """
        self.config = config or {}
        self.name = self.__class__.__name__
        self._cache: Dict[str, tuple] = {}  # Cache: {key: (data, timestamp)}
        self._cache_duration = self.config.get('cache_duration', 600)  # 10 minutes default
        self._rate_limit_delay = self.config.get('rate_limit_delay', 1.0)
        self._last_request_time = 0
        logger.info(f"Initialized {self.name} with config: {self.config}")

    @abstractmethod
    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch raw data from the provider

        Args:
            symbol: Stock symbol
            **kwargs: Additional provider-specific parameters

        Returns:
            Raw data dictionary

        Raises:
            Exception: If data fetching fails
        """
        pass

    @abstractmethod
    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """
        Format raw data into RAG-ready documents

        Args:
            data: Raw data from fetch_data()
            symbol: Stock symbol

        Returns:
            List of documents, each with 'text' and 'metadata' fields
        """
        pass

    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """
        Get provider metadata

        Returns:
            Dictionary with provider information (name, version, capabilities, etc.)
        """
        pass

    def execute(self, symbol: str, session: Optional['DataProviderSession'] = None, **kwargs) -> ProviderResult:
        """
        Execute the full provider pipeline: fetch + format

        Args:
            symbol: Stock symbol
            session: Optional DataProviderSession for request-scoped caching
            **kwargs: Additional parameters

        Returns:
            ProviderResult with status, data, and documents
        """
        start_time = time.time()

        # Remove session from kwargs to avoid passing it to fetch_data
        kwargs_without_session = {k: v for k, v in kwargs.items() if k != 'session'}

        # Check if session is provided and has data
        if session and session.has(self.name):
            logger.info(f"{self.name}: [SESSION HIT] Using session cache for {symbol}")
            cached_result = session.get(self.name)

            # If cached result is a ProviderResult, return it
            if isinstance(cached_result, ProviderResult):
                return cached_result

            # Otherwise, it's raw data - format and return
            documents = self.format_for_rag(cached_result, symbol)
            return ProviderResult(
                provider_name=self.name,
                status=ProviderStatus.CACHED,
                data=cached_result,
                documents=documents,
                metadata=self.get_metadata(),
                execution_time=time.time() - start_time,
                cached=True
            )

        try:
            # Check cache first (provider-level cache)
            cache_key = f"{symbol}_{str(kwargs_without_session)}"
            cached_data = self._get_from_cache(cache_key)

            if cached_data is not None:
                # Use cached data
                documents = self.format_for_rag(cached_data, symbol)
                execution_time = time.time() - start_time

                logger.info(f"{self.name}: Using cached data for {symbol} ({len(documents)} documents)")

                return ProviderResult(
                    provider_name=self.name,
                    status=ProviderStatus.CACHED,
                    data=cached_data,
                    documents=documents,
                    metadata=self.get_metadata(),
                    execution_time=execution_time,
                    cached=True
                )

            # Rate limiting
            self._apply_rate_limit()

            # Fetch fresh data
            logger.info(f"{self.name}: Fetching data for {symbol}")
            data = self.fetch_data(symbol, **kwargs_without_session)

            if not data:
                logger.warning(f"{self.name}: No data returned for {symbol}")
                return ProviderResult(
                    provider_name=self.name,
                    status=ProviderStatus.FAILED,
                    error="No data returned",
                    execution_time=time.time() - start_time
                )

            # Cache the data (provider-level cache)
            self._add_to_cache(cache_key, data)

            # Format for RAG
            documents = self.format_for_rag(data, symbol)

            execution_time = time.time() - start_time

            if not documents:
                logger.warning(f"{self.name}: No documents generated for {symbol}")
                status = ProviderStatus.PARTIAL
            else:
                status = ProviderStatus.SUCCESS
                logger.info(f"{self.name}: Successfully generated {len(documents)} documents for {symbol}")

            result = ProviderResult(
                provider_name=self.name,
                status=status,
                data=data,
                documents=documents,
                metadata=self.get_metadata(),
                execution_time=execution_time,
                cached=False
            )

            # Store in session if provided
            if session:
                logger.info(f"{self.name}: [SESSION STORE] Storing result in session for future use")
                session.set(self.name, result)

            return result

        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"{self.name}: Error processing {symbol}: {e}", exc_info=True)

            return ProviderResult(
                provider_name=self.name,
                status=ProviderStatus.FAILED,
                error=str(e),
                metadata=self.get_metadata(),
                execution_time=execution_time
            )

    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """Get data from cache if not expired"""
        if key in self._cache:
            data, timestamp = self._cache[key]
            if time.time() - timestamp < self._cache_duration:
                return data
            else:
                # Remove expired cache entry
                del self._cache[key]
        return None

    def _add_to_cache(self, key: str, data: Dict[str, Any]) -> None:
        """Add data to cache with current timestamp"""
        self._cache[key] = (data, time.time())

    def _apply_rate_limit(self) -> None:
        """Apply rate limiting between requests"""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time

        if time_since_last < self._rate_limit_delay:
            sleep_time = self._rate_limit_delay - time_since_last
            logger.debug(f"{self.name}: Rate limiting - sleeping {sleep_time:.2f}s")
            time.sleep(sleep_time)

        self._last_request_time = time.time()

    def clear_cache(self) -> None:
        """Clear all cached data"""
        self._cache.clear()
        logger.info(f"{self.name}: Cache cleared")

    def __repr__(self) -> str:
        return f"{self.name}(config={self.config})"
