"""
Embedding Factory

Creates embedding model instances based on configuration.
Supports: HuggingFace, OpenAI, Custom
"""

import logging
import os
import warnings

# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'  # Suppress TensorFlow INFO/WARNING logs
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'  # Disable oneDNN custom operations messages

# Suppress specific warnings
warnings.filterwarnings('ignore', category=DeprecationWarning, module='tensorflow')
warnings.filterwarnings('ignore', category=FutureWarning, module='tensorflow')

logger = logging.getLogger(__name__)


class EmbeddingFactory:
    """Factory for creating embedding model instances"""

    @staticmethod
    def create(config):
        """
        Create embedding model based on config.

        Args:
            config: ModularRAGConfig instance

        Returns:
            Embedding model instance
        """
        # Handle both dict and object config
        if hasattr(config, 'vector_store'):
            vector_store_config = config.vector_store
        elif isinstance(config, dict) and 'vector_store' in config:
            vector_store_config = config['vector_store']
        else:
            logger.warning(f"Config doesn't have vector_store attribute, using defaults")
            vector_store_config = {
                "embedder_type": "huggingface",
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2"
            }

        embedder_type = vector_store_config.get("embedder_type", "huggingface")
        model_name = vector_store_config.get("embedding_model", "sentence-transformers/all-MiniLM-L6-v2")

        logger.info(f"Creating embedding model: {embedder_type} - {model_name}")

        if embedder_type == "huggingface":
            try:
                from langchain_huggingface import HuggingFaceEmbeddings  # type: ignore
                return HuggingFaceEmbeddings(
                    model_name=model_name,
                    model_kwargs={'device': 'cpu'},
                    encode_kwargs={'normalize_embeddings': True}
                )
            except ImportError:
                logger.error("HuggingFace embeddings not available")
                raise

        elif embedder_type == "openai":
            try:
                from langchain_openai import OpenAIEmbeddings
                return OpenAIEmbeddings(model=model_name)
            except ImportError:
                logger.error("OpenAI embeddings not available")
                raise

        elif embedder_type == "fastembed":
            # Future: FastEmbed implementation
            raise NotImplementedError("FastEmbed not yet implemented")

        else:
            raise ValueError(f"Unsupported embedder type: {embedder_type}")
