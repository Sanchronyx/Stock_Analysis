"""ChromaDB Vector Store Implementation"""

from typing import List, Dict, Any, Optional
import logging
import os
from .base_vector_store import BaseVectorStore

logger = logging.getLogger(__name__)

# Try to import ChromaDB
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("ChromaDB not installed. Using simple in-memory store. Install with: pip install chromadb")


class ChromaVectorStore(BaseVectorStore):
    """ChromaDB vector store with embeddings"""

    def __init__(self, config):
        """Initialize ChromaDB store"""
        self.config = config

        # Handle both dict and object config
        try:
            if hasattr(config, 'vector_store'):
                vector_store_config = config.vector_store
            elif isinstance(config, dict) and 'vector_store' in config:
                vector_store_config = config['vector_store']
            else:
                # Fallback to defaults
                logger.warning(f"ChromaVectorStore: Config type {type(config)} doesn't have vector_store, using defaults")
                vector_store_config = {
                    "persist_directory": "./chroma_db",
                    "collection_name": "modular_rag_stock_analysis"
                }

            self.persist_dir = vector_store_config.get("persist_directory", "./chroma_db")
            self.collection_name = vector_store_config.get("collection_name", "modular_rag_stock_analysis")
            self.embedding_function = None
        except Exception as config_error:
            logger.error(f"Error parsing config in ChromaVectorStore.__init__: {config_error}, config type: {type(config)}, config: {config}")
            raise

        if CHROMADB_AVAILABLE:
            try:
                # Initialize ChromaDB client
                os.makedirs(self.persist_dir, exist_ok=True)

                self.client = chromadb.PersistentClient(
                    path=self.persist_dir,
                    settings=Settings(
                        anonymized_telemetry=False,
                        allow_reset=True
                    )
                )

                # Get or create collection with improved HNSW parameters
                # HNSW parameters:
                # - hnsw:space: Distance metric (cosine for semantic similarity)
                # - hnsw:M: Max connections per node (higher = better recall, more memory)
                # - hnsw:construction_ef: Size of dynamic candidate list during construction
                # - hnsw:search_ef: Size of dynamic candidate list during search
                self.collection = self.client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={
                        "hnsw:space": "cosine",
                        "hnsw:M": 16,  # Default is 16, good for most use cases
                        "hnsw:construction_ef": 100,  # Higher = better quality index
                        "hnsw:search_ef": 100  # Higher = better search quality
                    }
                )

                logger.info(f"Initialized ChromaDB vector store: {self.collection_name} (docs: {self.collection.count()})")
                self.use_chromadb = True

            except Exception as e:
                import traceback
                error_details = ''.join(traceback.format_exception(type(e), e, e.__traceback__))
                logger.warning(f"Failed to initialize ChromaDB: {e}. Falling back to in-memory store.")
                logger.debug(f"Full ChromaDB error traceback:\n{error_details}")
                self.use_chromadb = False
                self.documents = []
        else:
            logger.info(f"Initialized simple in-memory store (ChromaDB not available): {self.collection_name}")
            self.use_chromadb = False
            self.documents = []

    def add_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Add documents to vector store"""
        if not documents:
            return 0

        if self.use_chromadb:
            try:
                # Prepare documents for ChromaDB
                ids = [f"doc_{i}_{hash(doc.get('text', ''))}" for i, doc in enumerate(documents)]
                texts = [doc.get('text', '') for doc in documents]
                metadatas = [doc.get('metadata', {}) for doc in documents]

                # Use upsert instead of add to update existing documents (prevents warnings)
                self.collection.upsert(
                    ids=ids,
                    documents=texts,
                    metadatas=metadatas
                )

                total_docs = self.collection.count()
                logger.info(f"Upserted {len(documents)} documents to ChromaDB. Total documents: {total_docs}")
                return len(documents)

            except Exception as e:
                logger.error(f"Error adding documents to ChromaDB: {e}")
                return 0
        else:
            # Fallback: in-memory store
            self.documents.extend(documents)
            logger.info(f"Added {len(documents)} documents to in-memory store. Total: {len(self.documents)}")
            return len(documents)

    def search(
        self,
        query: str,
        k: int = 5,
        search_type: str = "similarity",
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        if self.use_chromadb:
            try:
                # Build ChromaDB filter
                where_filter = None
                if filter:
                    where_filter = {}
                    for key, value in filter.items():
                        # Convert metadata.symbol to symbol for ChromaDB
                        if key.startswith("metadata."):
                            actual_key = key.split(".", 1)[1]
                            where_filter[actual_key] = value
                        else:
                            where_filter[key] = value

                total_docs = self.collection.count()
                logger.debug(f"ChromaDB search: query='{query[:50]}...', k={k}, total_docs={total_docs}, filter={where_filter}")

                # Handle edge cases where collection is empty or too small
                if total_docs == 0:
                    logger.warning("ChromaDB collection is empty, returning no results")
                    return []

                # Ensure n_results is reasonable (ChromaDB HNSW requires at least some documents)
                # Request at most the number of documents available, minimum 1
                # Also ensure we don't request more than a reasonable limit (e.g., 100)
                n_results = max(1, min(k, total_docs, 100))

                try:
                    # Query ChromaDB
                    results = self.collection.query(
                        query_texts=[query],
                        n_results=n_results,
                        where=where_filter if where_filter else None
                    )
                except Exception as query_error:
                    # Handle ChromaDB HNSW errors gracefully
                    error_msg = str(query_error)
                    if "contigious 2D array" in error_msg or "ef or M is too small" in error_msg:
                        logger.warning(f"ChromaDB HNSW index error (likely filtered query returned 0 results): {error_msg}")
                        logger.info(f"Attempting query without filter to verify collection health...")
                        # Try without filter to see if collection has data
                        try:
                            results = self.collection.query(
                                query_texts=[query],
                                n_results=min(5, total_docs)
                            )
                            logger.info(f"Query without filter succeeded. Filter {where_filter} may not match any documents.")
                            # Return empty since filter doesn't match
                            return []
                        except Exception:
                            logger.error("Collection query failed even without filter. ChromaDB collection may be corrupted.")
                            return []
                    else:
                        # Re-raise other errors
                        raise

                # Convert ChromaDB results to standard format
                documents = []
                if results and results['documents'] and results['documents'][0]:
                    for i, text in enumerate(results['documents'][0]):
                        # ChromaDB returns distances, convert to similarity (1 - distance)
                        distance = results['distances'][0][i] if results.get('distances') else None
                        similarity = (1 - distance) if distance is not None else None

                        doc = {
                            'text': text,
                            'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                            'id': results['ids'][0][i],
                            'similarity': similarity,
                            'distance': distance
                        }
                        documents.append(doc)

                logger.debug(f"ChromaDB search returning {len(documents)} documents")
                return documents

            except Exception as e:
                logger.error(f"ChromaDB search error: {e}")
                return []
        else:
            # Fallback: in-memory simple search
            total_docs = len(self.documents)
            logger.info(f"In-memory search: query='{query[:50]}...', k={k}, total_docs={total_docs}, filter={filter}")

            filtered_docs = self.documents
            if filter:
                filtered_docs = [doc for doc in self.documents if self._matches_filter(doc, filter)]
                logger.info(f"After filtering: {len(filtered_docs)} documents match filter {filter}")

            # Return most recent documents
            results = filtered_docs[-k:] if len(filtered_docs) >= k else filtered_docs
            logger.info(f"Search returning {len(results)} documents")
            return results

    def _matches_filter(self, doc: Dict[str, Any], filter: Dict[str, Any]) -> bool:
        """Check if document matches filter criteria"""
        for key, value in filter.items():
            # Support nested metadata access
            if key.startswith("metadata."):
                metadata_key = key.split(".", 1)[1]
                if doc.get("metadata", {}).get(metadata_key) != value:
                    return False
            elif doc.get(key) != value:
                return False
        return True

    def delete(self, ids: List[str]) -> bool:
        """Delete documents by IDs"""
        if self.use_chromadb:
            try:
                self.collection.delete(ids=ids)
                logger.info(f"Deleted {len(ids)} documents from ChromaDB")
                return True
            except Exception as e:
                logger.error(f"Error deleting documents: {e}")
                return False
        else:
            logger.warning("Delete not implemented for in-memory store")
            return True

    def clear(self) -> bool:
        """Clear all documents"""
        if self.use_chromadb:
            try:
                # Delete and recreate collection
                self.client.delete_collection(name=self.collection_name)
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"}
                )
                logger.info("Cleared all documents from ChromaDB")
                return True
            except Exception as e:
                logger.error(f"Error clearing ChromaDB: {e}")
                return False
        else:
            self.documents = []
            logger.info("Cleared all documents from in-memory store")
            return True

    def warm_up(self):
        """Warm up ChromaDB"""
        if self.use_chromadb:
            try:
                # Perform a dummy query to warm up
                self.collection.query(query_texts=["warm up"], n_results=1)
                logger.debug("ChromaDB warmed up")
            except Exception:
                pass
