"""
Retrieval Module

This module handles RAG (Retrieval-Augmented Generation) query processing.

Architecture:
- RAG Query: Processes user queries, retrieves relevant chunks, and formats for LLM
- Supports various retrieval strategies (semantic search, hybrid search, reranking)
"""

from .rag_query import RAGQueryProcessor

__all__ = [
    "RAGQueryProcessor",
]

