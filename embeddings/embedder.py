"""
Text Embedding Generator

Purpose:
    Generates vector embeddings from text chunks using LangChain embedding models.

Responsibilities:
    - Load and manage embedding models (OpenAI, HuggingFace, local models)
    - Generate embeddings for text chunks
    - Handle batch embedding for efficiency
    - Support multiple embedding dimensions and models
    - Cache embeddings to avoid redundant computation
    - Handle API rate limits and retries

Input:
    - Text chunks from processing module
    - Embedding model configuration

Output:
    - Vector embeddings (lists of floats)
    - Embedding metadata (model used, dimensions, timestamp)

Dependencies:
    - LangChain for embedding interfaces
    - Provider-specific libraries (openai, sentence-transformers, etc.)
"""

import os
import logging
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
import hashlib
import json

try:
    from langchain_openai import OpenAIEmbeddings
    from langchain_community.embeddings import HuggingFaceEmbeddings
    from langchain_core.embeddings import Embeddings
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("LangChain not available, embedding functionality will be limited")

from .embedding_schema import create_embedding, validate_embedding

logger = logging.getLogger(__name__)


class Embedder:
    """
    Generates vector embeddings from text using LangChain.

    Abstracts different embedding model providers
    and provides a unified interface for embedding generation.
    Supports caching, batch processing, and error handling.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize embedder with configuration.

        Args:
            config: Configuration dictionary with embedding settings.
                   Expected structure:
                   {
                       "embeddings": {
                           "provider": "openai",  # openai, huggingface, local
                           "model": "text-embedding-3-small",
                           "batch_size": 100,
                           "cache_enabled": true,
                           "cache_path": "./cache/embeddings",
                           "openai": {"api_key": "...", "base_url": "..."},
                           "huggingface": {"model_name": "...", "device": "cpu"},
                           "local": {"model_path": "...", "device": "cpu"}
                       }
                   }
        """
        if not LANGCHAIN_AVAILABLE:
            raise ImportError("LangChain is required for embedding functionality. Install with: pip install langchain langchain-openai langchain-community")

        embedding_config = config.get("embeddings", {})

        self.provider = embedding_config.get("provider", "openai")
        self.model = embedding_config.get("model", "text-embedding-3-small")
        self.batch_size = embedding_config.get("batch_size", 100)
        self.cache_enabled = embedding_config.get("cache_enabled", True)
        self.cache_path = embedding_config.get("cache_path", "./cache/embeddings")

        # Initialize cache if enabled
        self.cache = {}
        if self.cache_enabled:
            self._init_cache()

        # Initialize embedding model
        self.embedding_model = self._init_embedding_model(embedding_config)

        # Get dimensions for validation
        self.dimensions = self._get_dimensions()

        logger.info(
            f"Embedder initialized: provider={self.provider}, model={self.model}, "
            f"dimensions={self.dimensions}, cache={self.cache_enabled}"
        )

    def _init_embedding_model(self, config: Dict[str, Any]) -> Embeddings:
        """Initialize the appropriate embedding model based on provider."""

        if self.provider == "openai":
            openai_config = config.get("openai", {})
            api_key = openai_config.get("api_key") or os.getenv("OPENAI_API_KEY")
            base_url = openai_config.get("base_url", "https://api.openai.com/v1")

            if not api_key:
                raise ValueError("OpenAI API key not found. Set OPENAI_API_KEY environment variable or provide in config.")

            return OpenAIEmbeddings(
                model=self.model,
                api_key=api_key,
                base_url=base_url,
                check_embedding_ctx_length=False  # Handle long texts gracefully
            )

        elif self.provider == "huggingface":
            hf_config = config.get("huggingface", {})
            model_name = hf_config.get("model_name", "sentence-transformers/all-MiniLM-L6-v2")
            device = hf_config.get("device", "cpu")

            return HuggingFaceEmbeddings(
                model_name=model_name,
                model_kwargs={"device": device}
            )

        elif self.provider == "local":
            # For local models, we'll use HuggingFace interface
            # In a real implementation, you might load custom models
            local_config = config.get("local", {})
            model_path = local_config.get("model_path", "")
            device = local_config.get("device", "cpu")

            if not model_path:
                raise ValueError("Local model path not specified in config")

            return HuggingFaceEmbeddings(
                model_name=model_path,
                model_kwargs={"device": device}
            )

        else:
            raise ValueError(f"Unsupported embedding provider: {self.provider}")

    def _init_cache(self):
        """Initialize embedding cache."""
        if not os.path.exists(self.cache_path):
            os.makedirs(self.cache_path, exist_ok=True)

        # Load existing cache if available
        cache_file = os.path.join(self.cache_path, "embedding_cache.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} cached embeddings")
            except Exception as e:
                logger.warning(f"Failed to load embedding cache: {e}")
                self.cache = {}

    def _save_cache(self):
        """Save embedding cache to disk."""
        if not self.cache_enabled:
            return

        cache_file = os.path.join(self.cache_path, "embedding_cache.json")
        try:
            with open(cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save embedding cache: {e}")

    def _get_cache_key(self, text: str) -> str:
        """Generate cache key for text."""
        return hashlib.sha256(f"{self.model}:{text}".encode()).hexdigest()

    def embed(self, text: str, use_cache: bool = True) -> List[float]:
        """
        Generate embedding for a single text chunk.

        Args:
            text: Text to embed
            use_cache: Whether to use cache (if enabled)

        Returns:
            Vector embedding as list of floats

        Raises:
            RuntimeError: If embedding generation fails
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for embedding")
            return [0.0] * self.dimensions

        # Check cache first
        if use_cache and self.cache_enabled:
            cache_key = self._get_cache_key(text)
            if cache_key in self.cache:
                return self.cache[cache_key]

        try:
            # Generate embedding
            embedding = self.embedding_model.embed_query(text)

            # Validate dimensions
            if len(embedding) != self.dimensions:
                logger.warning(f"Embedding dimensions mismatch: expected {self.dimensions}, got {len(embedding)}")

            # Cache result
            if use_cache and self.cache_enabled:
                cache_key = self._get_cache_key(text)
                self.cache[cache_key] = embedding
                self._save_cache()

            return embedding

        except Exception as e:
            error_msg = f"Failed to generate embedding for text: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e

    def embed_batch(self, texts: List[str], use_cache: bool = True) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batch.

        Args:
            texts: List of texts to embed
            use_cache: Whether to use cache (if enabled)

        Returns:
            List of vector embeddings
        """
        if not texts:
            return []

        embeddings = []

        # Process in batches for efficiency
        for i in range(0, len(texts), self.batch_size):
            batch_texts = texts[i:i + self.batch_size]
            logger.debug(f"Processing batch {i//self.batch_size + 1}: {len(batch_texts)} texts")

            try:
                # For providers that support batch embedding
                if hasattr(self.embedding_model, 'embed_documents'):
                    batch_embeddings = self.embedding_model.embed_documents(batch_texts)
                else:
                    # Fallback to individual embedding
                    batch_embeddings = []
                    for text in batch_texts:
                        embedding = self.embed(text, use_cache=use_cache)
                        batch_embeddings.append(embedding)

                embeddings.extend(batch_embeddings)

            except Exception as e:
                logger.warning(f"Batch embedding failed, falling back to individual: {str(e)}")
                # Fallback to individual embedding
                for text in batch_texts:
                    try:
                        embedding = self.embed(text, use_cache=use_cache)
                        embeddings.append(embedding)
                    except Exception as e2:
                        logger.error(f"Failed to embed text: {str(e2)}")
                        # Return zero vector on failure
                        embeddings.append([0.0] * self.dimensions)

        logger.info(f"Generated {len(embeddings)} embeddings for {len(texts)} texts")
        return embeddings

    def create_embedding_objects(
        self,
        chunk_ids: List[str],
        texts: List[str],
        version: str = "v1",
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate embeddings and create standardized embedding objects.

        Args:
            chunk_ids: List of chunk IDs corresponding to texts
            texts: List of texts to embed
            version: Embedding version
            metadata: Additional metadata for all embeddings

        Returns:
            List of standardized embedding dictionaries
        """
        if len(chunk_ids) != len(texts):
            raise ValueError("chunk_ids and texts must have the same length")

        embeddings = self.embed_batch(texts)

        embedding_objects = []
        for chunk_id, text, embedding_vector in zip(chunk_ids, texts, embeddings):
            embedding_obj = create_embedding(
                chunk_id=chunk_id,
                embedding_vector=embedding_vector,
                model=self.model,
                version=version,
                metadata=metadata
            )

            # Validate embedding
            is_valid, error = validate_embedding(embedding_obj)
            if is_valid:
                embedding_objects.append(embedding_obj)
            else:
                logger.warning(f"Invalid embedding created: {error}")

        return embedding_objects

    def get_dimensions(self) -> int:
        """
        Get the dimensionality of embeddings produced by this model.

        Returns:
            Number of dimensions in the embedding vectors
        """
        return self.dimensions

    def _get_dimensions(self) -> int:
        """Determine embedding dimensions by generating a test embedding."""
        try:
            test_embedding = self.embedding_model.embed_query("test")
            return len(test_embedding)
        except Exception as e:
            logger.warning(f"Failed to determine embedding dimensions: {e}")
            # Default dimensions based on provider
            if self.provider == "openai":
                if "ada-002" in self.model:
                    return 1536
                elif "3-small" in self.model:
                    return 1536
                elif "3-large" in self.model:
                    return 3072
                else:
                    return 1536
            elif self.provider == "huggingface":
                # Most sentence transformers are 384 dimensions
                return 384
            else:
                return 384  # Safe default

