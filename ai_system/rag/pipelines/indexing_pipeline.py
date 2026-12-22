"""
Indexing Pipeline

Fetches stock data from providers, processes it, and stores in vector database.

Flow:
    Input: {"symbol": "2330"}
    → Fetch data from enabled providers
    → Aggregate documents
    → Embed documents
    → Store in vector database
    Output: {"documents_added": 45, "success": True}
"""

from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class IndexingPipeline:
    """
    Pipeline for indexing stock data into vector store.

    This pipeline:
    1. Fetches data from all enabled providers
    2. Aggregates and processes documents
    3. Embeds documents
    4. Stores in vector database
    """

    def __init__(self, aggregator, vector_store, embedding_model, config):
        """
        Initialize indexing pipeline.

        Args:
            aggregator: DataAggregator instance
            vector_store: Vector store instance
            embedding_model: Embedding model instance
            config: ModularRAGConfig instance
        """
        self.aggregator = aggregator
        self.vector_store = vector_store
        self.embedding_model = embedding_model
        self.config = config
        self._warmed_up = False

        logger.info("Initialized IndexingPipeline")

    def warm_up(self) -> None:
        """Warm up the pipeline (load models, establish connections)"""
        if self._warmed_up:
            return

        logger.info("Warming up indexing pipeline...")

        # Warm up embedding model
        if hasattr(self.embedding_model, 'warm_up'):
            self.embedding_model.warm_up()

        # Warm up vector store
        if hasattr(self.vector_store, 'warm_up'):
            self.vector_store.warm_up()

        self._warmed_up = True
        logger.info("Indexing pipeline warmed up")

    def run(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run the indexing pipeline.

        Args:
            inputs: Dictionary with "symbol" key

        Returns:
            Dictionary with indexing results

        Example:
            result = pipeline.run({"symbol": "2330"})
            # Returns: {"documents_added": 45, "success": True, "metadata": {...}}
        """

        symbol = inputs.get("symbol")
        if not symbol:
            return {
                "success": False,
                "error": "No symbol provided",
                "documents_added": 0
            }

        logger.info(f"Running indexing pipeline for symbol: {symbol}")

        # Extract session if provided
        session = inputs.get("session")

        try:
            # Step 1: Aggregate data from providers
            parallel = self.config.aggregation.get("parallel", True)
            aggregation_result = self.aggregator.aggregate_data(symbol, parallel=parallel, session=session)

            documents = aggregation_result.documents

            if not documents:
                # Only fail if we have zero documents
                return {
                    "success": False,
                    "error": aggregation_result.error or "No documents generated",
                    "documents_added": 0,
                    "metadata": aggregation_result.metadata
                }

            # Log warning if minimum providers not met, but continue with available documents
            if not aggregation_result.success:
                logger.warning(f"Minimum providers not met for {symbol}, but proceeding with {len(documents)} documents from available providers")

            logger.info(f"Aggregated {len(documents)} documents")

            # Step 2: Process documents (chunking if needed)
            processed_docs = self._process_documents(documents)

            # Step 3: Add to vector store (embedding happens inside)
            added_count = self.vector_store.add_documents(processed_docs)

            logger.info(f"Added {added_count} documents to vector store")

            return {
                "success": True,
                "documents_added": added_count,
                "symbol": symbol,
                "metadata": {
                    "aggregation": aggregation_result.metadata,
                    "processed_documents": len(processed_docs),
                    "providers_used": aggregation_result.metadata.get("successful_providers", [])
                }
            }

        except Exception as e:
            logger.error(f"Error in indexing pipeline: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "documents_added": 0
            }

    def _process_documents(self, documents: list) -> list:
        """
        Process documents (chunking, cleaning, etc.)

        Args:
            documents: Raw documents from aggregator

        Returns:
            Processed documents ready for embedding
        """
        # For now, pass through
        # Future: Add document splitting, cleaning, enrichment
        return documents

    def __repr__(self):
        return f"IndexingPipeline(providers={len(self.aggregator.providers)}, vector_store={self.vector_store.__class__.__name__})"
