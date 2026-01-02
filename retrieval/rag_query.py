"""
RAG Query Processor

Purpose:
    Processes user queries and retrieves relevant context for LLM generation.

Responsibilities:
    - Accept user queries (natural language)
    - Generate query embeddings
    - Perform semantic search in vector store
    - Apply reranking (optional) for better relevance
    - Format retrieved chunks for LLM context
    - Support hybrid search (semantic + keyword)
    - Handle query expansion and refinement
    - Return ranked results with relevance scores

Input:
    - User query (text)
    - Retrieval configuration (top_k, filters, etc.)

Output:
    - Ranked list of relevant chunks with:
        * Chunk text content
        * Similarity scores
        * Source document metadata
        * Formatted context for LLM

Dependencies:
    - Embeddings module (for query embedding)
    - Vector store module (for similarity search)
    - Metadata module (for lineage tracing)
    - Optional reranking models
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from ..embeddings import Embedder, VectorStore
from ..metadata import MetadataStore

logger = logging.getLogger(__name__)


class RAGQueryProcessor:
    """
    Processes queries and retrieves relevant context for RAG applications.

    Handles the retrieval side of RAG, preparing context
    for LLM-based generation systems with source attribution.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize RAG query processor with configuration.

        Args:
            config: Configuration dictionary with retrieval settings.
                   Expected structure:
                   {
                       "retrieval": {
                           "default_top_k": 5,
                           "max_top_k": 50,
                           "reranking": {"enabled": false},
                           "hybrid_search": {"enabled": false}
                       }
                   }
        """
        retrieval_config = config.get("retrieval", {})

        self.default_top_k = retrieval_config.get("default_top_k", 5)
        self.max_top_k = retrieval_config.get("max_top_k", 50)
        self.reranking_enabled = retrieval_config.get("reranking", {}).get("enabled", False)
        self.hybrid_search_enabled = retrieval_config.get("hybrid_search", {}).get("enabled", False)

        # Initialize components
        self.embedder = Embedder(config)
        self.vector_store = VectorStore(config)
        self.vector_store.initialize()  # Ensure vector store is ready
        self.metadata_store = MetadataStore(config)

        logger.info(
            f"RAGQueryProcessor initialized: top_k={self.default_top_k}, "
            f"reranking={self.reranking_enabled}, hybrid={self.hybrid_search_enabled}"
        )

    def query(
        self,
        query_text: str,
        top_k: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process a query and retrieve relevant chunks with full context.

        Args:
            query_text: User query text
            top_k: Number of results to return (default: configured default)
            filters: Optional metadata filters
            version: Optional embedding version filter

        Returns:
            Dictionary containing:
            - query: Original query
            - results: List of relevant chunks with scores and metadata
            - context: Formatted context string for LLM
            - sources: Source attribution information
            - execution_time: Query processing time
        """
        start_time = datetime.now()

        # Validate and set defaults
        top_k = min(top_k or self.default_top_k, self.max_top_k)

        # Generate query embedding
        logger.debug(f"Generating embedding for query: {query_text[:50]}...")
        query_embedding = self.embedder.embed(query_text)

        # Perform vector search
        logger.debug(f"Searching for top {top_k} similar chunks...")
        search_results = self.vector_store.search(
            query_vector=query_embedding,
            top_k=top_k,
            filters=filters,
            version=version
        )

        # Enrich results with full metadata and lineage
        enriched_results = []
        for result in search_results:
            chunk_id = result["chunk_id"]

            # Get chunk metadata
            chunk_metadata = self.metadata_store.get_chunk(chunk_id)
            if not chunk_metadata:
                logger.warning(f"Chunk metadata not found for {chunk_id}")
                continue

            # Get document metadata
            doc_id = chunk_metadata["doc_id"]
            document_metadata = self.metadata_store.get_document(doc_id)

            # Get lineage trace for debugging
            lineage_trace = self.metadata_store.trace_embedding_to_source(result["embedding_id"])

            enriched_result = {
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "score": result["score"],
                "chunk_text": chunk_metadata["chunk_text"],
                "chunk_index": chunk_metadata["chunk_index"],
                "chunk_metadata": {
                    "token_count": chunk_metadata["token_count"],
                    "char_count": chunk_metadata["char_count"],
                    "created_at": chunk_metadata["created_at"]
                },
                "document_metadata": document_metadata or {},
                "lineage_trace": lineage_trace,
                "embedding_metadata": result["metadata"]
            }

            enriched_results.append(enriched_result)

        # Format context for LLM
        context = self.format_context(enriched_results)

        # Extract source information
        sources = self._extract_sources(enriched_results)

        execution_time = (datetime.now() - start_time).total_seconds()

        result = {
            "query": query_text,
            "query_embedding_shape": len(query_embedding),
            "results": enriched_results,
            "total_results": len(enriched_results),
            "context": context,
            "sources": sources,
            "execution_time": execution_time,
            "top_k_requested": top_k,
            "filters_applied": filters,
            "version_filter": version
        }

        logger.info(
            f"Query processed in {execution_time:.2f}s: "
            f"{len(enriched_results)} results for '{query_text[:30]}...'"
        )

        return result

    def hybrid_search(self, query_text: str, top_k: Optional[int] = None) -> Dict[str, Any]:
        """
        Perform hybrid search (semantic + keyword) - simplified implementation.

        Note: This is a basic implementation. Production systems would use
        more sophisticated hybrid search with dedicated keyword indices.

        Args:
            query_text: User query text
            top_k: Number of results to return

        Returns:
            Query results with hybrid search information
        """
        if not self.hybrid_search_enabled:
            logger.info("Hybrid search disabled, falling back to semantic search")
            return self.query(query_text, top_k)

        # For now, just do semantic search with additional keyword filtering
        # In production, this would combine BM25 keyword search with vector search
        semantic_results = self.query(query_text, top_k=top_k * 2)  # Get more candidates

        # Simple keyword filtering (can be enhanced)
        keyword_filtered = []
        query_keywords = set(query_text.lower().split())

        for result in semantic_results["results"]:
            chunk_text_lower = result["chunk_text"].lower()
            keyword_matches = sum(1 for keyword in query_keywords
                                if keyword in chunk_text_lower)
            if keyword_matches > 0:
                result_copy = result.copy()
                result_copy["keyword_matches"] = keyword_matches
                keyword_filtered.append(result_copy)

        # Sort by combined score (semantic + keyword boost)
        for result in keyword_filtered:
            result["combined_score"] = result["score"] - (result["keyword_matches"] * 0.1)

        keyword_filtered.sort(key=lambda x: x["combined_score"])
        top_results = keyword_filtered[:top_k or self.default_top_k]

        result = semantic_results.copy()
        result["results"] = top_results
        result["total_results"] = len(top_results)
        result["search_type"] = "hybrid"
        result["context"] = self.format_context(top_results)

        return result

    def format_context(self, results: List[Dict[str, Any]]) -> str:
        """
        Format retrieved chunks into LLM context string with source attribution.

        Args:
            results: List of enriched result dictionaries

        Returns:
            Formatted context string for LLM prompt
        """
        if not results:
            return "No relevant context found."

        context_parts = []
        context_parts.append("Relevant context from documents:")

        for i, result in enumerate(results, 1):
            chunk_text = result["chunk_text"].strip()
            doc_metadata = result.get("document_metadata", {})
            source = doc_metadata.get("source", "unknown")
            title = doc_metadata.get("title", f"Document {result['doc_id']}")
            score = result["score"]

            context_parts.append(f"\n[{i}] Source: {title} ({source})")
            context_parts.append(f"    Relevance: {score:.4f}")
            context_parts.append(f"    Content: {chunk_text}")
            context_parts.append("")  # Empty line between sources

        context = "\n".join(context_parts)

        # Add instruction for LLM
        full_context = f"""{context}

Instructions: Use the above context to answer the user's question.
If the context doesn't contain relevant information, say so.
Always cite your sources using the bracketed numbers [1], [2], etc."""

        return full_context

    def generate_rag_prompt(self, query_text: str, context: str) -> str:
        """
        Generate a complete RAG prompt for LLM consumption.

        Args:
            query_text: User's question
            context: Formatted context from retrieval

        Returns:
            Complete prompt ready for LLM
        """
        prompt = f"""You are a helpful assistant that answers questions based on provided context.

Question: {query_text}

{context}

Answer:"""

        return prompt

    def _extract_sources(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract source information from query results.

        Args:
            results: List of enriched result dictionaries

        Returns:
            List of source attribution dictionaries
        """
        sources = []

        for result in results:
            doc_metadata = result.get("document_metadata", {})

            source_info = {
                "doc_id": result["doc_id"],
                "chunk_id": result["chunk_id"],
                "source_type": doc_metadata.get("source", "unknown"),
                "title": doc_metadata.get("title", f"Document {result['doc_id']}"),
                "author": doc_metadata.get("author", "Unknown"),
                "created_at": doc_metadata.get("created_at", "Unknown"),
                "file_path": doc_metadata.get("file_path", "Unknown"),
                "score": result["score"],
                "chunk_index": result["chunk_index"],
                "token_count": result["chunk_metadata"]["token_count"]
            }

            sources.append(source_info)

        return sources

    def get_stats(self) -> Dict[str, Any]:
        """
        Get retrieval system statistics.

        Returns:
            Dictionary with system statistics
        """
        vector_stats = self.vector_store.get_stats()
        metadata_stats = self.metadata_store.get_statistics()

        return {
            "vector_store": vector_stats,
            "metadata_store": metadata_stats,
            "retrieval_config": {
                "default_top_k": self.default_top_k,
                "max_top_k": self.max_top_k,
                "reranking_enabled": self.reranking_enabled,
                "hybrid_search_enabled": self.hybrid_search_enabled
            }
        }

    def validate_system_health(self) -> Dict[str, Any]:
        """
        Validate that the retrieval system is ready for queries.

        Returns:
            Health check results
        """
        health = {
            "overall_status": "healthy",
            "checks": {},
            "issues": []
        }

        # Check vector store
        try:
            vector_stats = self.vector_store.get_stats()
            if vector_stats.get("total_embeddings", 0) == 0:
                health["issues"].append("No embeddings found in vector store")
                health["overall_status"] = "warning"
            health["checks"]["vector_store"] = "healthy"
        except Exception as e:
            health["issues"].append(f"Vector store error: {e}")
            health["checks"]["vector_store"] = "error"
            health["overall_status"] = "error"

        # Check metadata store
        try:
            metadata_stats = self.metadata_store.get_statistics()
            if metadata_stats.get("chunks_count", 0) == 0:
                health["issues"].append("No chunks found in metadata store")
                health["overall_status"] = "warning"
            health["checks"]["metadata_store"] = "healthy"
        except Exception as e:
            health["issues"].append(f"Metadata store error: {e}")
            health["checks"]["metadata_store"] = "error"
            health["overall_status"] = "error"

        # Check embedder
        try:
            test_embedding = self.embedder.embed("test")
            if len(test_embedding) != self.embedder.dimensions:
                health["issues"].append("Embedder dimension mismatch")
                health["overall_status"] = "warning"
            health["checks"]["embedder"] = "healthy"
        except Exception as e:
            health["issues"].append(f"Embedder error: {e}")
            health["checks"]["embedder"] = "error"
            health["overall_status"] = "error"

        return health

