"""
Modular Stock RAG - Simple Configuration-Driven Interface

Usage:
    results = modular_stock_rag(
        values={
            "providers.yfinance": True,
            "providers.yu_cheng": True,
            "providers.news_api": Truue,
            "vector_store_type": "chroma",
            "embedder_type": "huggingface",
            "embedder.model": "all-MiniLM-L6-v2",
            "retriever.search_type": "similarity",
            "retriever.k": 20,
            "llm.provider": "gemini",
            "llm.model": "gemini-2.5-flash-lite",
            "aggregation.strategy": "weighted",
            "aggregation.parallel": True
        }
    )

    # Index stock data
    indexing_pipeline = results["indexing_pipeline"]
    indexing_pipeline.run({"symbol": "2330"})

    # Query
    query_pipeline = results["query_pipeline"]
    response = query_pipeline.run({"query": "Should I buy stock 2330?"})
    print(response["answer"])
"""

from typing import Dict, Any, Optional, List
import logging

from .config import ModularRAGConfig
from .data_aggregator import DataAggregator, AggregationResult
from .pipelines.indexing_pipeline import IndexingPipeline
from .pipelines.query_pipeline import QueryPipeline
from .vector_stores.vector_store_factory import VectorStoreFactory
from .embeddings.embedding_factory import EmbeddingFactory
from .llms.llm_factory import LLMFactory

logger = logging.getLogger(__name__)


def modular_stock_rag(values: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Create a modular stock RAG system with simple configuration.

    Args:
        values: Configuration dictionary with component selections

    Returns:
        Dictionary containing initialized pipelines:
        {
            "indexing_pipeline": IndexingPipeline,
            "query_pipeline": QueryPipeline,
            "aggregator": DataAggregator,
            "config": ModularRAGConfig
        }

    Example:
        results = modular_stock_rag({
            "providers.yfinance": True,
            "providers.yu_cheng": True,
            "vector_store_type": "chroma",
            "embedder_type": "huggingface",
            "llm.provider": "gemini",
            "retriever.k": 20
        })

        # Index data
        results["indexing_pipeline"].run({"symbol": "2330"})

        # Query
        response = results["query_pipeline"].run({
            "query": "What is the ML prediction for stock 2330?"
        })
    """

    # Create base config
    config = ModularRAGConfig()

    # Apply user values
    if values:
        config = _apply_config_values(config, values)

    logger.info("Initializing modular stock RAG system...")

    # Initialize factories
    vector_store = VectorStoreFactory.create(config)
    embedding_model = EmbeddingFactory.create(config)
    llm = LLMFactory.create(config)

    # Initialize aggregator
    aggregator = DataAggregator(config)

    # Create pipelines
    indexing_pipeline = IndexingPipeline(
        aggregator=aggregator,
        vector_store=vector_store,
        embedding_model=embedding_model,
        config=config
    )

    query_pipeline = QueryPipeline(
        vector_store=vector_store,
        llm=llm,
        config=config
    )

    logger.info("Modular stock RAG system initialized successfully")

    return {
        "indexing_pipeline": indexing_pipeline,
        "query_pipeline": query_pipeline,
        "aggregator": aggregator,
        "vector_store": vector_store,
        "config": config
    }


def _apply_config_values(config: ModularRAGConfig, values: Dict[str, Any]) -> ModularRAGConfig:
    """
    Apply configuration values using dot notation.

    Supports:
        - providers.yfinance: True/False
        - providers.yu_cheng: True/False
        - vector_store_type: "chroma" | "faiss" | "pinecone"
        - embedder_type: "huggingface" | "openai"
        - embedder.model: "model-name"
        - retriever.search_type: "similarity" | "mmr"
        - retriever.k: int
        - llm.provider: "gemini" | "openai"
        - llm.model: "model-name"
        - aggregation.strategy: "weighted" | "priority" | "all"
        - aggregation.parallel: True/False
    """

    for key, value in values.items():
        parts = key.split(".")

        # Provider enable/disable
        if parts[0] == "providers" and len(parts) == 2:
            provider_name = parts[1]
            if value:
                config.enable_provider(provider_name)
            else:
                config.disable_provider(provider_name)

        # Vector store type
        elif key == "vector_store_type":
            config.vector_store["type"] = value

        # Embedder type (standalone, no dot) - ignore, it's informational only
        elif key == "embedder_type":
            pass  # Ignore - the actual model is set via embedder.model

        # Embedder configuration (with dot notation)
        elif parts[0] == "embedder" and len(parts) == 2:
            # embedder.model, embedder.dimension, etc.
            if parts[1] == "model":
                config.swap_embedding_model(value)
            else:
                config.vector_store[parts[1]] = value

        # Retriever configuration
        elif parts[0] == "retriever" and len(parts) == 2:
            config.retriever[parts[1]] = value

        # LLM configuration
        elif parts[0] == "llm" and len(parts) == 2:
            if parts[1] == "provider":
                config.llm["provider"] = value
            elif parts[1] == "model":
                config.llm["model"] = value
            else:
                config.llm[parts[1]] = value

        # Aggregation configuration
        elif parts[0] == "aggregation" and len(parts) == 2:
            config.aggregation[parts[1]] = value

        # Document processing
        elif parts[0] == "document" and len(parts) >= 2:
            if len(parts) == 2:
                config.document_processing[parts[1]] = value
            else:
                # document.chunk_size, document.chunk_overlap
                key_path = ".".join(parts[1:])
                config.document_processing[key_path] = value

        # Direct mapping
        else:
            logger.warning(f"Unknown configuration key: {key}")

    return config


# Convenience function for quick setup
def quick_stock_rag(
    providers: Optional[List[str]] = None,
    vector_store: str = "chroma",
    llm: str = "gemini"
) -> Dict[str, Any]:
    """
    Quick setup with sensible defaults.

    Args:
        providers: List of provider names to enable (default: ["yfinance", "yu_cheng_predictor"])
        vector_store: Vector store type (default: "chroma")
        llm: LLM provider (default: "gemini")

    Returns:
        Results dictionary with pipelines

    Example:
        results = quick_stock_rag(
            providers=["yfinance", "yu_cheng_predictor"],
            vector_store="chroma",
            llm="gemini"
        )
    """

    # Default to free providers
    if providers is None:
        providers = ["yfinance", "yu_cheng_predictor", "fred", "twse"]

    # Build values dict
    values = {
        "vector_store_type": vector_store,
        "llm.provider": llm,
        "aggregation.parallel": True
    }

    # Set provider flags
    all_providers = ["yfinance", "yu_cheng_predictor", "news_api",
                    "alpha_vantage", "finnhub", "marketstack", "fred", "twse"]
    for provider in all_providers:
        values[f"providers.{provider}"] = provider in providers

    return modular_stock_rag(values)
