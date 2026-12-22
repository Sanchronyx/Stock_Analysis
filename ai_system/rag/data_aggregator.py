"""
Data Aggregator - Central Orchestrator for Modular RAG System

This orchestrator:
1. Manages all data providers
2. Executes data collection from enabled providers
3. Aggregates results based on configured strategy
4. Feeds unified results to the agent system

Architecture:
    Data Providers → Aggregator → Unified Documents → Vector Store → Agent System
"""

from typing import Dict, Any, List, Optional, TYPE_CHECKING
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from dataclasses import dataclass

from .config import ModularRAGConfig, default_config
from .data_providers.base_provider import BaseDataProvider, ProviderResult, ProviderStatus

if TYPE_CHECKING:
    from .data_provider_session import DataProviderSession
from .data_providers.yahoo_finance_fetcher import YFinanceProvider
from .data_providers.yu_cheng_provider import YuChengPredictorProvider
from .data_providers.yu_cheng_extra_data_provider import YuChengExtraDataProvider
from .data_providers.news_api_provider import NewsAPIProvider
from .data_providers.marketstack_provider import MarketStackProvider
from .data_providers.fred_provider import FREDProvider
from .data_providers.twse_provider import TWSEProvider
from .data_providers.finmind_provider import FinMindProvider

logger = logging.getLogger(__name__)


@dataclass
class AggregationResult:
    """
    Result from data aggregation

    Attributes:
        symbol: Stock symbol
        documents: All documents from all providers
        provider_results: Individual provider results
        metadata: Aggregation metadata
        success: Whether aggregation was successful
        error: Error message if failed
    """
    symbol: str
    documents: List[Dict[str, Any]]
    provider_results: Dict[str, ProviderResult]
    metadata: Dict[str, Any]
    success: bool
    error: Optional[str] = None


class DataAggregator:
    """
    Central orchestrator for modular RAG data collection.

    Manages all data providers and aggregates their results into
    a unified document set for the agent system.
    """

    def __init__(self, config: Optional[ModularRAGConfig] = None):
        """
        Initialize the data aggregator

        Args:
            config: ModularRAGConfig instance (uses default if None)
        """
        self.config = config or default_config
        self.providers: Dict[str, BaseDataProvider] = {}

        # Initialize enabled providers
        self._initialize_providers()

        logger.info(f"DataAggregator initialized with {len(self.providers)} enabled providers")

    def _initialize_providers(self) -> None:
        """Initialize all enabled data providers"""
        provider_classes = {
            "yfinance": YFinanceProvider,
            "yu_cheng_predictor": YuChengPredictorProvider,
            "yu_cheng_extra_data": YuChengExtraDataProvider,
            "news_api": NewsAPIProvider,
            "marketstack": MarketStackProvider,
            "fred": FREDProvider,
            "twse": TWSEProvider,
            "finmind": FinMindProvider
        }

        for provider_name, provider_config in self.config.providers.items():
            if not provider_config.enabled:
                logger.info(f"Provider '{provider_name}' is disabled, skipping")
                continue

            provider_class = provider_classes.get(provider_name)
            if not provider_class:
                logger.warning(f"Provider class for '{provider_name}' not found")
                continue

            try:
                # Initialize provider with its config
                provider = provider_class(config=provider_config.config)
                self.providers[provider_name] = provider
                logger.info(f"Initialized provider: {provider_name}")

            except Exception as e:
                logger.error(f"Failed to initialize provider '{provider_name}': {e}")

    def aggregate_data(self, symbol: str, parallel: bool = True,
                      session: Optional['DataProviderSession'] = None, **kwargs) -> AggregationResult:
        """
        Aggregate data from all enabled providers for a stock

        Args:
            symbol: Stock symbol
            parallel: Whether to execute providers in parallel
            session: Optional DataProviderSession for request-scoped caching
            **kwargs: Additional parameters passed to providers

        Returns:
            AggregationResult with unified documents and metadata
        """
        if session:
            logger.info(f"Starting data aggregation for {symbol} (parallel={parallel}, with session)")
        else:
            logger.info(f"Starting data aggregation for {symbol} (parallel={parallel})")

        if not self.providers:
            logger.error("No providers enabled")
            return AggregationResult(
                symbol=symbol,
                documents=[],
                provider_results={},
                metadata={"error": "No providers enabled"},
                success=False,
                error="No providers enabled"
            )

        # Pass session to providers via kwargs
        if session:
            kwargs['session'] = session

        # Execute providers
        if parallel:
            provider_results = self._execute_providers_parallel(symbol, **kwargs)
        else:
            provider_results = self._execute_providers_sequential(symbol, **kwargs)

        # Aggregate results
        return self._aggregate_results(symbol, provider_results)

    def _execute_providers_parallel(self, symbol: str, **kwargs) -> Dict[str, ProviderResult]:
        """Execute all providers in parallel using ThreadPoolExecutor"""
        provider_results = {}

        # Sort providers by priority
        sorted_providers = sorted(
            self.providers.items(),
            key=lambda x: self.config.providers[x[0]].priority
        )

        with ThreadPoolExecutor(max_workers=len(self.providers)) as executor:
            # Submit all provider tasks
            future_to_provider = {
                executor.submit(provider.execute, symbol, **kwargs): name
                for name, provider in sorted_providers
            }

            # Collect results as they complete
            for future in as_completed(future_to_provider):
                provider_name = future_to_provider[future]
                try:
                    result = future.result()
                    provider_results[provider_name] = result
                    logger.info(f"Provider '{provider_name}' completed: {result.status.value}")

                except Exception as e:
                    logger.error(f"Provider '{provider_name}' failed with exception: {e}")
                    provider_results[provider_name] = ProviderResult(
                        provider_name=provider_name,
                        status=ProviderStatus.FAILED,
                        error=str(e)
                    )

        return provider_results

    def _execute_providers_sequential(self, symbol: str, **kwargs) -> Dict[str, ProviderResult]:
        """Execute providers sequentially by priority"""
        provider_results = {}

        # Sort providers by priority
        sorted_providers = sorted(
            self.providers.items(),
            key=lambda x: self.config.providers[x[0]].priority
        )

        for provider_name, provider in sorted_providers:
            try:
                logger.info(f"Executing provider: {provider_name}")
                result = provider.execute(symbol, **kwargs)
                provider_results[provider_name] = result
                logger.info(f"Provider '{provider_name}' completed: {result.status.value}")

            except Exception as e:
                logger.error(f"Provider '{provider_name}' failed: {e}")
                provider_results[provider_name] = ProviderResult(
                    provider_name=provider_name,
                    status=ProviderStatus.FAILED,
                    error=str(e)
                )

        return provider_results

    def _aggregate_results(self, symbol: str, provider_results: Dict[str, ProviderResult]) -> AggregationResult:
        """
        Aggregate provider results into unified document set

        Args:
            symbol: Stock symbol
            provider_results: Results from all providers

        Returns:
            AggregationResult with aggregated documents
        """
        all_documents = []
        successful_providers = []
        failed_providers = []

        # Collect documents from all providers
        for provider_name, result in provider_results.items():
            if result.is_success() and result.has_data():
                all_documents.extend(result.documents)
                successful_providers.append(provider_name)
            else:
                failed_providers.append(provider_name)

        # Check minimum provider requirement
        min_providers = self.config.aggregation.get('min_providers', 2)
        success = len(successful_providers) >= min_providers

        if not success:
            error_msg = f"Only {len(successful_providers)} providers succeeded, minimum is {min_providers}"
            logger.warning(error_msg)

            if self.config.aggregation.get('fail_on_all_errors', False) and len(successful_providers) == 0:
                return AggregationResult(
                    symbol=symbol,
                    documents=[],
                    provider_results=provider_results,
                    metadata={
                        "total_providers": len(provider_results),
                        "successful_providers": successful_providers,
                        "failed_providers": failed_providers
                    },
                    success=False,
                    error="All providers failed"
                )

        # Apply aggregation strategy
        strategy = self.config.aggregation.get('strategy', 'weighted')

        if strategy == 'weighted':
            # Weight documents by provider importance
            all_documents = self._apply_weighted_strategy(all_documents)
        elif strategy == 'priority':
            # Sort documents by provider priority
            all_documents = self._apply_priority_strategy(all_documents, provider_results)
        # 'all' strategy: keep all documents as-is

        # Build metadata
        metadata = {
            "total_documents": len(all_documents),
            "total_providers": len(provider_results),
            "successful_providers": successful_providers,
            "failed_providers": failed_providers,
            "aggregation_strategy": strategy,
            "provider_stats": {
                name: {
                    "status": result.status.value,
                    "document_count": len(result.documents) if result.documents else 0,
                    "execution_time": result.execution_time,
                    "cached": result.cached
                }
                for name, result in provider_results.items()
            }
        }

        logger.info(
            f"Aggregation complete for {symbol}: {len(all_documents)} documents "
            f"from {len(successful_providers)} providers"
        )

        return AggregationResult(
            symbol=symbol,
            documents=all_documents,
            provider_results=provider_results,
            metadata=metadata,
            success=success,
            error=None if success else error_msg
        )

    def _apply_weighted_strategy(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply weighted strategy to documents"""
        weights = self.config.aggregation.get('weights', {})

        for doc in documents:
            provider = doc.get('metadata', {}).get('data_provider')
            if provider and provider in weights:
                # Add weight to document metadata
                doc['metadata']['provider_weight'] = weights[provider]
            else:
                doc['metadata']['provider_weight'] = 1.0  # Default weight

        # Sort by weight (higher weight first)
        documents.sort(key=lambda x: x.get('metadata', {}).get('provider_weight', 1.0), reverse=True)

        return documents

    def _apply_priority_strategy(self, documents: List[Dict[str, Any]],
                                 provider_results: Dict[str, ProviderResult]) -> List[Dict[str, Any]]:
        """Apply priority strategy to documents"""
        # Create priority map
        priority_map = {
            name: self.config.providers[name].priority
            for name in provider_results.keys()
            if name in self.config.providers
        }

        for doc in documents:
            provider = doc.get('metadata', {}).get('data_provider')
            if provider and provider in priority_map:
                doc['metadata']['provider_priority'] = priority_map[provider]
            else:
                doc['metadata']['provider_priority'] = 999  # Low priority

        # Sort by priority (lower number = higher priority)
        documents.sort(key=lambda x: x.get('metadata', {}).get('provider_priority', 999))

        return documents

    def get_provider_status(self) -> Dict[str, Any]:
        """Get status of all providers"""
        return {
            "total_providers": len(self.providers),
            "enabled_providers": list(self.providers.keys()),
            "provider_info": {
                name: provider.get_metadata()
                for name, provider in self.providers.items()
            }
        }

    def enable_provider(self, provider_name: str) -> bool:
        """Enable a provider"""
        if provider_name not in self.config.providers:
            logger.warning(f"Provider '{provider_name}' not found in config")
            return False

        self.config.enable_provider(provider_name)
        self._initialize_providers()  # Reinitialize providers
        return True

    def disable_provider(self, provider_name: str) -> bool:
        """Disable a provider"""
        if provider_name not in self.config.providers:
            logger.warning(f"Provider '{provider_name}' not found in config")
            return False

        self.config.disable_provider(provider_name)

        if provider_name in self.providers:
            del self.providers[provider_name]
            logger.info(f"Disabled provider: {provider_name}")

        return True

    def clear_all_caches(self) -> None:
        """Clear cache for all providers"""
        for provider in self.providers.values():
            provider.clear_cache()
        logger.info("Cleared all provider caches")
