"""
Modular RAG System for Stock Analysis

A flexible, component-based RAG architecture inspired by modular-rag principles.
Each data provider is independent and can be swapped or configured dynamically.

Architecture:
    Data Providers → Data Aggregator → Vector Store → Retriever → Agent System

Usage (Simple Interface):
    from modular_rag import modular_stock_rag

    results = modular_stock_rag({
        "providers.yfinance": True,
        "providers.yu_cheng_predictor": True,
        "vector_store_type": "chroma",
        "embedder_type": "huggingface",
        "llm.provider": "gemini",
        "retriever.k": 20
    })

    # Index
    results["indexing_pipeline"].run({"symbol": "2330"})

    # Query
    response = results["query_pipeline"].run({"query": "Analyze 2330"})
    print(response["answer"])

Components:
    - data_providers/: Swappable data source modules (YFinance, Yu Cheng ML, News, etc.)
    - pipelines/: Indexing and query pipelines
    - vector_stores/: Vector store implementations (ChromaDB, FAISS, etc.)
    - embeddings/: Embedding model factories
    - llms/: LLM factories (Gemini, OpenAI, Anthropic)
    - config.py: Configuration management
    - modular_stock_rag.py: Simple interface (like modular-rag)
"""

__version__ = "1.0.0"

# Simple interface (like modular-rag)
from .modular_stock_rag import modular_stock_rag, quick_stock_rag

# Core components (for advanced usage)
from .config import ModularRAGConfig, DataProviderConfig
from .data_aggregator import DataAggregator, AggregationResult
from .pipelines import IndexingPipeline, QueryPipeline

# Service wrapper for backend integration
from .modular_agent_integration import ModularRAGService

__all__ = [
    # Main entry points
    "modular_stock_rag",
    "quick_stock_rag",

    # Core components
    "ModularRAGConfig",
    "DataProviderConfig",
    "DataAggregator",
    "AggregationResult",
    "IndexingPipeline",
    "QueryPipeline",

    # Service wrapper
    "ModularRAGService",
]
