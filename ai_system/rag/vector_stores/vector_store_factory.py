"""
Vector Store Factory

Creates vector store instances based on configuration.
Supports: ChromaDB, FAISS, Pinecone, Qdrant
"""

import logging
from typing import Any
from .chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


class VectorStoreFactory:
    """Factory for creating vector store instances"""

    @staticmethod
    def create(config: Any):
        """
        Create vector store based on config.

        Args:
            config: ModularRAGConfig instance

        Returns:
            Vector store instance

        Raises:
            ValueError: If vector store type is not supported
        """
        # Handle both dict and object config
        try:
            if hasattr(config, 'vector_store'):
                vector_store_config = config.vector_store
            elif isinstance(config, dict) and 'vector_store' in config:
                vector_store_config = config['vector_store']
            else:
                logger.warning(f"Config doesn't have vector_store attribute, using default 'chroma'")
                vector_store_config = {"type": "chroma"}

            store_type = vector_store_config.get("type", "chroma")
        except Exception as e:
            logger.error(f"Error accessing vector_store config: {e}, config type: {type(config)}")
            raise

        logger.info(f"Creating vector store: {store_type}")

        if store_type == "chroma":
            return ChromaVectorStore(config)

        elif store_type == "faiss":
            # Future implementation
            raise NotImplementedError("FAISS vector store not yet implemented")

        elif store_type == "pinecone":
            # Future implementation
            raise NotImplementedError("Pinecone vector store not yet implemented")

        elif store_type == "qdrant":
            # Future implementation
            raise NotImplementedError("Qdrant vector store not yet implemented")

        else:
            raise ValueError(f"Unsupported vector store type: {store_type}")
