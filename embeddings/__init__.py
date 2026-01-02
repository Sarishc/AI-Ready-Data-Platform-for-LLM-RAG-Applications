"""
Embeddings Module

This module handles text embedding generation and vector storage.

Architecture:
- Embedder: Generates vector embeddings from text chunks using LangChain
- VectorStore: Manages vector database operations using FAISS
- EmbeddingSchema: Defines standardized embedding structure
- Supports multiple embedding models and versioning
"""

from .embedder import Embedder
from .vector_store import VectorStore
from .embedding_schema import create_embedding, validate_embedding, get_embedding_key, parse_embedding_key

__all__ = [
    "Embedder",
    "VectorStore",
    "create_embedding",
    "validate_embedding",
    "get_embedding_key",
    "parse_embedding_key",
]

