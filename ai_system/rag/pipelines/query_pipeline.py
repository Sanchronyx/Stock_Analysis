"""
Query Pipeline

Retrieves relevant documents and generates answers using LLM.

Flow:
    Input: {"query": "Should I buy stock 2330?", "symbol": "2330"}
    → Retrieve relevant documents from vector store
    → Build prompt with context
    → Generate answer with LLM
    Output: {"answer": "...", "sources": [...], "metadata": {...}}
"""

from typing import Dict, Any, List, Optional
import logging
import sys
import os

# Import prompt templates
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from prompts.prompt_templates import get_prompt_template

logger = logging.getLogger(__name__)


class QueryPipeline:
    """
    Pipeline for querying the RAG system.

    This pipeline:
    1. Retrieves relevant documents based on query
    2. Builds prompt with context
    3. Generates answer using LLM
    4. Returns answer with sources
    """

    def __init__(self, vector_store, llm, config):
        """
        Initialize query pipeline.

        Args:
            vector_store: Vector store instance
            llm: LLM instance
            config: ModularRAGConfig instance
        """
        self.vector_store = vector_store
        self.llm = llm
        self.config = config
        self._warmed_up = False

        logger.info("Initialized QueryPipeline")

    def warm_up(self) -> None:
        """Warm up the pipeline (load models, establish connections)"""
        if self._warmed_up:
            return

        logger.info("Warming up query pipeline...")

        # Warm up vector store
        if hasattr(self.vector_store, 'warm_up'):
            self.vector_store.warm_up()

        # Warm up LLM
        if hasattr(self.llm, 'warm_up'):
            self.llm.warm_up()

        self._warmed_up = True
        logger.info("Query pipeline warmed up")

    def run(
        self,
        inputs: Dict[str, Any],
        include_outputs_from: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Run the query pipeline.

        Args:
            inputs: Dictionary with "query" key and optional "symbol" key
            include_outputs_from: List of component names to include outputs from

        Returns:
            Dictionary with answer and metadata

        Example:
            result = pipeline.run({
                "query": "Should I buy stock 2330?",
                "symbol": "2330"  # Optional: filter by symbol
            })
            # Returns: {
            #     "answer": "Based on the analysis...",
            #     "sources": [...],
            #     "metadata": {...}
            # }
        """

        query = inputs.get("query")
        if not query:
            return {
                "answer": "No query provided",
                "sources": [],
                "metadata": {"error": "No query provided"}
            }

        symbol = inputs.get("symbol")
        analysis_type = inputs.get("analysis_type", "general")

        logger.debug(f"Running query pipeline: '{query[:50]}...'")

        try:
            # Step 1: Retrieve relevant documents
            retrieval_result = self._retrieve_documents(query, symbol)

            if not retrieval_result["documents"]:
                return {
                    "answer": "No relevant information found in the database.",
                    "sources": [],
                    "metadata": {"error": "No documents retrieved"}
                }

            logger.debug(f"Retrieved {len(retrieval_result['documents'])} documents")

            # Log document types for debugging
            doc_types = [d.get('metadata', {}).get('type', 'unknown') for d in retrieval_result['documents']]
            logger.info(f"Retrieved document types: {doc_types}")
            ml_count = sum(1 for t in doc_types if 'ml' in t.lower())
            logger.info(f"ML documents in retrieval: {ml_count}/{len(doc_types)}")

            # Step 2: Build prompt
            prompt_result = self._build_prompt(query, retrieval_result["documents"], analysis_type)

            # Step 3: Generate answer
            llm_result = self._generate_answer(prompt_result["prompt"])

            # Step 4: Format response
            response = {
                "answer": llm_result["answer"],
                "sources": self._format_sources(retrieval_result["documents"]),
                "metadata": {
                    "documents_retrieved": len(retrieval_result["documents"]),
                    "analysis_type": analysis_type,
                    "symbol": symbol
                }
            }

            # Include intermediate outputs if requested
            if include_outputs_from:
                if "prompt_builder" in include_outputs_from:
                    response["prompt_builder"] = prompt_result

                if "docs_for_generation" in include_outputs_from:
                    response["docs_for_generation"] = retrieval_result

                if "retriever" in include_outputs_from:
                    response["retriever"] = retrieval_result

            logger.debug("Query pipeline completed successfully")
            return response

        except Exception as e:
            logger.error(f"Error in query pipeline: {e}", exc_info=True)
            return {
                "answer": f"Error processing query: {str(e)}",
                "sources": [],
                "metadata": {"error": str(e)}
            }

    def _retrieve_documents(self, query: str, symbol: Optional[str] = None) -> Dict[str, Any]:
        """
        Retrieve relevant documents from vector store.

        Args:
            query: Search query
            symbol: Optional symbol filter

        Returns:
            Dictionary with retrieved documents
        """
        # Handle both dict and object config
        if hasattr(self.config, 'retriever'):
            retriever_config = self.config.retriever
        elif isinstance(self.config, dict) and 'retriever' in self.config:
            retriever_config = self.config['retriever']
        else:
            logger.warning(f"Config doesn't have retriever attribute, using defaults")
            retriever_config = {"k": 5, "search_type": "similarity"}

        logger.info(f"QueryPipeline: config type = {type(self.config)}, retriever = {retriever_config}")

        k = retriever_config.get("k", 5)
        search_type = retriever_config.get("search_type", "similarity")

        logger.info(f"QueryPipeline: Retrieving with k={k}, search_type={search_type}")

        # Build filter
        filter_dict = {}
        if symbol:
            # Symbol is stored in metadata, not at top level
            filter_dict["metadata.symbol"] = symbol

        # Retrieve documents
        documents = self.vector_store.search(
            query=query,
            k=k,
            search_type=search_type,
            filter=filter_dict if filter_dict else None
        )

        return {
            "documents": documents,
            "query": query,
            "k": k,
            "search_type": search_type
        }

    def _build_prompt(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        analysis_type: str
    ) -> Dict[str, Any]:
        """
        Build prompt with context from retrieved documents.

        Args:
            query: User query
            documents: Retrieved documents
            analysis_type: Type of analysis

        Returns:
            Dictionary with prompt
        """

        # Build context from documents
        context_parts = []
        for i, doc in enumerate(documents, 1):
            text = doc.get("text", "")
            metadata = doc.get("metadata", {})
            provider = metadata.get("data_provider", "unknown")
            doc_type = metadata.get("type", "unknown")

            context_parts.append(f"[Document {i} - {provider}/{doc_type}]\n{text}\n")

        context = "\n".join(context_parts)

        # Get prompt template from modular prompt registry
        template = get_prompt_template(analysis_type)
        prompt = template.format(context=context, query=query)

        return {
            "prompt": prompt,
            "template": template,
            "context": context,
            "analysis_type": analysis_type
        }

    def _generate_answer(self, prompt: str) -> Dict[str, Any]:
        """
        Generate answer using LLM.

        Args:
            prompt: Formatted prompt

        Returns:
            Dictionary with answer
        """
        answer = self.llm.generate(prompt)

        return {
            "answer": answer,
            "model": self.llm.model_name if hasattr(self.llm, 'model_name') else "unknown"
        }

    def _format_sources(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Format source documents for response.

        Args:
            documents: Retrieved documents

        Returns:
            List of formatted sources
        """
        sources = []

        for doc in documents:
            metadata = doc.get("metadata", {})

            source = {
                "provider": metadata.get("data_provider", "unknown"),
                "type": metadata.get("type", "unknown"),
                "symbol": metadata.get("symbol", "unknown"),
                "preview": doc.get("text", "")[:200] + "...",
                "similarity": doc.get("similarity"),
                "distance": doc.get("distance")
            }

            # Add type-specific metadata
            if "signal" in metadata:
                source["signal"] = metadata["signal"]
                source["confidence"] = metadata.get("confidence")

            if "url" in metadata:
                source["url"] = metadata["url"]

            sources.append(source)

        return sources

    def __repr__(self):
        # Handle both dict and object config
        if hasattr(self.config, 'retriever'):
            retriever_config = self.config.retriever
        elif isinstance(self.config, dict) and 'retriever' in self.config:
            retriever_config = self.config['retriever']
        else:
            retriever_config = {"search_type": "similarity"}

        search_type = retriever_config.get('search_type', 'similarity')
        return f"QueryPipeline(llm={self.llm.__class__.__name__}, retriever={search_type})"
