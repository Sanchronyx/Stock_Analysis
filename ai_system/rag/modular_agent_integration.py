"""
Modular RAG Integration for Backend

This module integrates the new modular RAG system with the Flask backend.
It provides a clean interface for stock analysis using the modular_stock_rag system.
"""

import os
import sys
import logging
import threading
import time
from typing import Dict, Any, Optional, Set, TYPE_CHECKING

if TYPE_CHECKING:
    from .data_provider_session import DataProviderSession

# Import from same directory (rag folder)
from .modular_stock_rag import modular_stock_rag, quick_stock_rag

logger = logging.getLogger(__name__)

# Global lock for preventing concurrent indexing of same stock
_indexing_locks: Dict[str, threading.Lock] = {}
_indexing_locks_lock = threading.Lock()
_currently_indexing: Set[str] = set()

# Cache to track recently indexed stocks (stock_symbol -> timestamp)
_recently_indexed: Dict[str, float] = {}
_recent_index_ttl = 60  # Skip re-indexing if indexed within 60 seconds


class ModularRAGService:
    """
    Service for integrating modular RAG system with backend.

    This replaces the old agent_integration with a simpler,
    more modular approach using the new RAG system.
    """

    def __init__(self, gemini_api_key: Optional[str] = None, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the modular RAG service.

        Args:
            gemini_api_key: Google Gemini API key (will use env var if not provided)
            config: Optional configuration dict for modular_stock_rag
        """
        self.gemini_api_key = gemini_api_key or os.getenv('GEMINI_API_KEY')
        self.config = config or {}
        self.rag_system = None
        self.is_initialized = False

        logger.info("Modular RAG Service created")

    def initialize(self):
        """Initialize the modular RAG system."""
        try:
            logger.info("Initializing Modular RAG System...")

            # Set default config if not provided
            if not self.config:
                self.config = {
                    # Providers configuration (API keys loaded from .env)
                    "providers.yfinance": True,
                    "providers.yu_cheng_predictor": True,
                    "providers.news_api": True,  # NEWS_API_KEY in .env
                    "providers.fred": True,  # FRED_API_KEY in .env
                    "providers.twse": True,  # No API key needed
                    "providers.finmind": True,  # FINMIND_API_TOKEN in .env
                    "providers.marketstack": False,  # Disabled - free tier doesn't support Taiwan stocks

                    # Vector store
                    "vector_store_type": "chroma",

                    # Embeddings (free HuggingFace)
                    "embedder_type": "huggingface",
                    "embedder.model": "sentence-transformers/all-MiniLM-L6-v2",

                    # Retriever
                    "retriever.search_type": "similarity",
                    "retriever.k": 25,

                    # LLM (Gemini)
                    "llm.provider": "gemini",
                    "llm.model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
                    "llm.temperature": 0.1,

                    # Aggregation
                    "aggregation.strategy": "weighted",
                    "aggregation.parallel": True
                }

            # Initialize modular RAG
            self.rag_system = modular_stock_rag(self.config)

            # Warm up pipelines
            logger.info("Warming up pipelines...")
            self.rag_system["indexing_pipeline"].warm_up()
            self.rag_system["query_pipeline"].warm_up()

            self.is_initialized = True
            logger.info("Modular RAG System initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Modular RAG Service: {e}", exc_info=True)
            raise RuntimeError(f"Modular RAG initialization failed: {e}") from e

    def index_stock(self, stock_symbol: str, session: Optional['DataProviderSession'] = None) -> Dict[str, Any]:
        """
        Index a stock's data into the RAG system.

        Uses locking to prevent duplicate concurrent indexing of the same stock.

        Args:
            stock_symbol: Stock symbol (e.g., '2330', 'AAPL')
            session: Optional DataProviderSession for request-scoped caching

        Returns:
            Dictionary with indexing results
        """
        if not self.is_initialized:
            raise RuntimeError("Service not initialized. Call initialize() first.")

        # Check if recently indexed (skip to reduce log spam)
        current_time = time.time()
        with _indexing_locks_lock:
            if stock_symbol in _recently_indexed:
                time_since_index = current_time - _recently_indexed[stock_symbol]
                if time_since_index < _recent_index_ttl:
                    logger.debug(f"Stock {stock_symbol} was indexed {time_since_index:.1f}s ago, using cached data")
                    return {
                        "success": True,
                        "documents_added": 0,
                        "cached": True,
                        "message": f"Using recently indexed data (indexed {time_since_index:.1f}s ago)"
                    }

        # Get or create lock for this stock symbol
        with _indexing_locks_lock:
            if stock_symbol not in _indexing_locks:
                _indexing_locks[stock_symbol] = threading.Lock()
            stock_lock = _indexing_locks[stock_symbol]

        # Check if already indexing
        with _indexing_locks_lock:
            if stock_symbol in _currently_indexing:
                logger.debug(f"Stock {stock_symbol} is already being indexed by another request, waiting...")

        # Acquire lock (will wait if another thread is indexing this stock)
        with stock_lock:
            # Double-check recently indexed after acquiring lock
            with _indexing_locks_lock:
                if stock_symbol in _recently_indexed:
                    time_since_index = current_time - _recently_indexed[stock_symbol]
                    if time_since_index < _recent_index_ttl:
                        logger.debug(f"Stock {stock_symbol} was just indexed by another request, using cached data")
                        return {
                            "success": True,
                            "documents_added": 0,
                            "cached": True,
                            "message": f"Using recently indexed data (indexed {time_since_index:.1f}s ago)"
                        }

            # Mark as currently indexing
            with _indexing_locks_lock:
                _currently_indexing.add(stock_symbol)

            try:
                logger.info(f"Indexing stock: {stock_symbol}")

                indexing_pipeline = self.rag_system["indexing_pipeline"]
                result = indexing_pipeline.run({"symbol": stock_symbol, "session": session})

                if result["success"]:
                    logger.info(f"Successfully indexed {result['documents_added']} documents for {stock_symbol}")
                    # Mark as recently indexed
                    with _indexing_locks_lock:
                        _recently_indexed[stock_symbol] = time.time()
                else:
                    logger.error(f"Failed to index {stock_symbol}: {result.get('error')}")

                return result

            except Exception as e:
                logger.error(f"Error indexing stock {stock_symbol}: {e}", exc_info=True)
                return {
                    "success": False,
                    "error": str(e),
                    "documents_added": 0
                }

            finally:
                # Remove from currently indexing set
                with _indexing_locks_lock:
                    _currently_indexing.discard(stock_symbol)

    def query(self, query: str, stock_symbol: Optional[str] = None,
              analysis_type: str = "general", session: Optional['DataProviderSession'] = None) -> Dict[str, Any]:
        """
        Query the RAG system.

        Args:
            query: User's question
            stock_symbol: Optional stock symbol to filter results
            analysis_type: Type of analysis (general, investment, technical, prediction, risk)
            session: Optional DataProviderSession for request-scoped caching

        Returns:
            Dictionary with answer and sources
        """
        if not self.is_initialized:
            raise RuntimeError("Service not initialized. Call initialize() first.")

        try:
            logger.debug(f"Processing query: '{query[:50]}...' (analysis_type: {analysis_type})")

            query_pipeline = self.rag_system["query_pipeline"]

            inputs = {
                "query": query,
                "analysis_type": analysis_type,
                "session": session
            }

            if stock_symbol:
                inputs["symbol"] = stock_symbol

            response = query_pipeline.run(inputs)

            logger.debug(f"Query processed successfully, {len(response.get('sources', []))} sources used")

            return response

        except Exception as e:
            logger.error(f"Error processing query: {e}", exc_info=True)
            return {
                "answer": f"Error processing query: {str(e)}",
                "sources": [],
                "metadata": {"error": str(e)}
            }

    def get_recommendation(self, stock_symbol: str, query: Optional[str] = None) -> Dict[str, Any]:
        """
        Get investment recommendation for a stock.

        Args:
            stock_symbol: Stock symbol
            query: Optional custom query (default: "Should I buy {stock}?")

        Returns:
            Dictionary with recommendation
        """
        if not query:
            query = f"Based on all available data including ML predictions, technical indicators, and risk metrics, should I buy stock {stock_symbol}? Provide a clear recommendation."

        # Use investment analysis type
        return self.query(query, stock_symbol=stock_symbol, analysis_type="investment")

    def get_technical_analysis(self, stock_symbol: str) -> Dict[str, Any]:
        """
        Get technical analysis for a stock.

        Args:
            stock_symbol: Stock symbol

        Returns:
            Dictionary with technical analysis
        """
        query = f"Provide technical analysis for stock {stock_symbol} including indicators, support/resistance levels, and momentum."

        return self.query(query, stock_symbol=stock_symbol, analysis_type="technical")

    def get_ml_prediction_analysis(self, stock_symbol: str) -> Dict[str, Any]:
        """
        Get ML prediction analysis for a stock.

        Args:
            stock_symbol: Stock symbol

        Returns:
            Dictionary with ML prediction interpretation
        """
        query = f"What is the ML model prediction for stock {stock_symbol}? Explain the signal, confidence, and ensemble model weights."

        return self.query(query, stock_symbol=stock_symbol, analysis_type="prediction")

    def get_risk_analysis(self, stock_symbol: str) -> Dict[str, Any]:
        """
        Get risk analysis for a stock.

        Args:
            stock_symbol: Stock symbol

        Returns:
            Dictionary with risk analysis
        """
        query = f"Analyze the investment risks for stock {stock_symbol} including volatility, drawdown, and other risk metrics."

        return self.query(query, stock_symbol=stock_symbol, analysis_type="risk")

    def get_stats(self) -> Dict[str, Any]:
        """Get system statistics."""
        if not self.is_initialized:
            return {"error": "Service not initialized"}

        try:
            aggregator = self.rag_system["aggregator"]
            status = aggregator.get_provider_status()

            return {
                "initialized": True,
                "enabled_providers": status["enabled_providers"],
                "total_providers": status["total_providers"]
            }

        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {"error": str(e)}


# Global service instance
_service_instance: Optional[ModularRAGService] = None


def initialize_modular_rag_service(gemini_api_key: Optional[str] = None,
                                   config: Optional[Dict[str, Any]] = None) -> ModularRAGService:
    """
    Initialize the global modular RAG service.

    Args:
        gemini_api_key: Google Gemini API key
        config: Optional configuration dict

    Returns:
        Initialized ModularRAGService instance
    """
    global _service_instance

    if _service_instance is not None:
        logger.warning("Modular RAG Service already initialized, returning existing instance")
        return _service_instance

    _service_instance = ModularRAGService(gemini_api_key=gemini_api_key, config=config)
    _service_instance.initialize()

    return _service_instance


def get_modular_rag_service() -> Optional[ModularRAGService]:
    """
    Get the global modular RAG service instance.

    Returns:
        ModularRAGService instance or None if not initialized
    """
    return _service_instance


# Backward compatibility functions (for existing backend code)
def sync_get_recommendation(stock_id: str, query: Optional[str] = None) -> Dict[str, Any]:
    """
    Synchronous version of get_recommendation (for Flask compatibility).

    Args:
        stock_id: Stock symbol
        query: Optional custom query

    Returns:
        Dictionary with recommendation
    """
    service = get_modular_rag_service()

    if service is None:
        return {"error": "Modular RAG Service not initialized"}

    try:
        # First, ensure stock is indexed
        service.index_stock(stock_id)

        # Then get recommendation
        return service.get_recommendation(stock_id, query)

    except Exception as e:
        logger.error(f"Error in sync_get_recommendation: {e}")
        return {"error": str(e)}


def sync_process_query(query: str, stock_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Synchronous version of query (for Flask compatibility).

    Args:
        query: User's question
        stock_id: Optional stock symbol

    Returns:
        Dictionary with answer and sources
    """
    service = get_modular_rag_service()

    if service is None:
        return {"error": "Modular RAG Service not initialized"}

    try:
        # If stock_id provided, ensure it's indexed
        if stock_id:
            service.index_stock(stock_id)

        # Process query
        return service.query(query, stock_symbol=stock_id, analysis_type="general")

    except Exception as e:
        logger.error(f"Error in sync_process_query: {e}")
        return {"error": str(e)}
