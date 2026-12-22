"""
Configuration for Modular RAG System

Define which data providers are enabled and their configurations.
This allows dynamic swapping of components similar to modular-rag.
"""

from typing import Dict, Any, List
from dataclasses import dataclass, field


@dataclass
class DataProviderConfig:
    """Configuration for a single data provider"""
    enabled: bool = True
    priority: int = 1  # Higher priority providers are queried first
    timeout: int = 30  # Timeout in seconds
    cache_duration: int = 600  # Cache duration in seconds (10 minutes default)
    rate_limit_delay: float = 1.0  # Delay between requests in seconds
    config: Dict[str, Any] = field(default_factory=dict)  # Provider-specific config


@dataclass
class ModularRAGConfig:
    """Main configuration for the modular RAG system"""

    # Data Provider Configurations
    providers: Dict[str, DataProviderConfig] = field(default_factory=lambda: {
        "yfinance": DataProviderConfig(
            enabled=False,  # DISABLED - Replaced by TWSE + FinMind (better data, no rate limits)
            priority=99,  # Lowest priority
            timeout=30,
            cache_duration=600,
            rate_limit_delay=3.0,
            config={
                "period": "3mo",
                "interval": "1d",
                "include_technical_indicators": True,
                "include_risk_metrics": True
            }
        ),
        "news_api": DataProviderConfig(
            enabled=True,  # RE-ENABLED - Provides important news sentiment
            priority=5,
            timeout=20,
            cache_duration=1800,  # 30 minutes
            rate_limit_delay=1.0,
            config={
                "max_articles": 12,  # Reduced from 20 to prevent dominance in retrieval (was 57% of results)
                "language": "en,zh",  # English and Chinese
                "sort_by": "relevancy"
            }
        ),
        "marketstack": DataProviderConfig(
            enabled=False,  # Disabled - free tier doesn't support Taiwan stocks
            priority=3,
            timeout=20,
            cache_duration=3600,  # 1 hour
            rate_limit_delay=1.0,
            config={
                "limit": 100,
                "include_eod": True,
                "include_intraday": False
            }
        ),
        "yu_cheng_predictor": DataProviderConfig(
            enabled=True,  # ENABLED - provides critical ML predictions
            priority=2,  # HIGH PRIORITY - ML predictions are critical for analysis
            timeout=10,
            cache_duration=86400,  # 24 hours
            rate_limit_delay=0.5,
            config={
                "mode": "latest",
                "include_confidence": True,
                "include_historical": True,
                "historical_days": 30
            }
        ),
        "fred": DataProviderConfig(
            enabled=True,  # RE-ENABLED - Provides important macro economic context
            priority=6,
            timeout=20,
            cache_duration=86400,  # 24 hours (macro data changes slowly)
            rate_limit_delay=0.5,
            config={
                "lookback_days": 90,
                "series": [
                    "taiwan_policy_rate",
                    "taiwan_gdp_growth",
                    "taiwan_cpi",
                    "us_federal_funds",
                    "us_10y_treasury",
                    "twd_usd",
                    "vix"
                ]
            }
        ),
        "twse": DataProviderConfig(
            enabled=True,
            priority=1,  # HIGHEST PRIORITY - Only source for real-time current prices
            timeout=30,
            cache_duration=30,  # 30 seconds cache for real-time prices
            rate_limit_delay=0.3,
            config={
                "lookback_days": 7,  # Reduced from 30 for faster response (4x fewer API calls)
                "include_institutional": True,
                "include_market_index": True,
                "include_breadth": True
            }
        ),
        "finmind": DataProviderConfig(
            enabled=True,
            priority=4,  # High priority - free, no rate limits, Taiwan-specific
            timeout=20,
            cache_duration=1800,  # 30 minutes
            rate_limit_delay=0,  # No rate limits!
            config={
                "lookback_days": 90,
                "include_price": True,
                "include_institutional": True,
                "include_financials": True,
                "include_revenue": True
            }
        ),
        "yu_cheng_extra_data": DataProviderConfig(
            enabled=True,
            priority=3,  # High priority - curated dividend/EPS data
            timeout=5,
            cache_duration=3600,  # 1 hour
            rate_limit_delay=0,  # No rate limits (local CSV files)
            config={}
        )
    })

    # Vector Store Configuration
    vector_store: Dict[str, Any] = field(default_factory=lambda: {
        "type": "chroma",  # Can swap: "chroma", "faiss", "pinecone", etc.
        "persist_directory": "./chroma_db",
        "collection_name": "modular_rag_stock_analysis",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",  # Swappable embeddings
        "distance_metric": "cosine"
    })

    # Retriever Configuration
    retriever: Dict[str, Any] = field(default_factory=lambda: {
        "search_type": "similarity",  # Can swap: "similarity", "mmr", "similarity_score_threshold"
        "k": 25,  # Number of documents to retrieve
        "score_threshold": 0.5,  # For similarity_score_threshold search
        "fetch_k": 50,  # For MMR (2x k value)
        "lambda_mult": 0.5,  # For MMR diversity
        "include_metadata": True
    })

    # LLM Configuration
    llm: Dict[str, Any] = field(default_factory=lambda: {
        "provider": "gemini",  # Can swap: "gemini", "openai", "anthropic", etc.
        "model": "gemini-2.5-flash-lite",
        "temperature": 0.1,
        "max_tokens": 2048
    })

    # Document Processing Configuration
    document_processing: Dict[str, Any] = field(default_factory=lambda: {
        "chunk_size": 1000,
        "chunk_overlap": 200,
        "enable_enrichment": False,  # LLM-based document enrichment (like modular-rag)
        "enrichment_prompt": "Summarize the key financial insights from this document:"
    })

    # Aggregation Strategy
    aggregation: Dict[str, Any] = field(default_factory=lambda: {
        "strategy": "weighted",  # Can be: "weighted", "priority", "all"
        "weights": {  # Provider importance weights for "weighted" strategy
            "twse": 0.25,  # HIGHEST WEIGHT - Only source for real-time current prices + market data
            "finmind": 0.25,  # HIGHEST WEIGHT - Comprehensive Taiwan data (financials, revenue, technicals) - NO RATE LIMITS
            "yu_cheng_predictor": 0.20,  # VERY HIGH - Critical ML predictions and signals
            "yu_cheng_extra_data": 0.15,  # High weight - curated dividend/EPS yields
            "news_api": 0.10,  # News sentiment
            "fred": 0.05,  # Macro economic data
            "yfinance": 0.00,  # DISABLED - Replaced by TWSE + FinMind
            "marketstack": 0.00  # Disabled
        },
        "min_providers": 1,  # Minimum number of providers that must succeed (lowered to reduce failures)
        "fail_on_all_errors": False  # Whether to fail if all providers error
    })

    def get_enabled_providers(self) -> List[str]:
        """Get list of enabled provider names"""
        return [name for name, config in self.providers.items() if config.enabled]

    def get_provider_by_priority(self) -> List[str]:
        """Get enabled providers sorted by priority"""
        enabled = [(name, config) for name, config in self.providers.items() if config.enabled]
        sorted_providers = sorted(enabled, key=lambda x: x[1].priority)
        return [name for name, _ in sorted_providers]

    def enable_provider(self, provider_name: str) -> None:
        """Enable a data provider"""
        if provider_name in self.providers:
            self.providers[provider_name].enabled = True

    def disable_provider(self, provider_name: str) -> None:
        """Disable a data provider"""
        if provider_name in self.providers:
            self.providers[provider_name].enabled = False

    def swap_vector_store(self, store_type: str, **kwargs) -> None:
        """Swap the vector store type"""
        self.vector_store["type"] = store_type
        self.vector_store.update(kwargs)

    def swap_llm(self, provider: str, model: str, **kwargs) -> None:
        """Swap the LLM provider and model"""
        self.llm["provider"] = provider
        self.llm["model"] = model
        self.llm.update(kwargs)

    def swap_embedding_model(self, model_name: str) -> None:
        """Swap the embedding model"""
        self.vector_store["embedding_model"] = model_name


# Default configuration instance
default_config = ModularRAGConfig()
