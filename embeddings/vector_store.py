"""
Vector Store Manager

Purpose:
    Manages vector database operations for storing and retrieving embeddings using FAISS.

Responsibilities:
    - Initialize and manage FAISS vector indices
    - Insert embeddings with associated metadata
    - Perform similarity search (k-nearest neighbors)
    - Update and delete vectors
    - Manage collections/indexes with versioning support
    - Handle batch operations efficiently
    - Support filtering by metadata

Input:
    - Embeddings and associated metadata
    - Query vectors for search
    - Filter criteria

Output:
    - Search results with similarity scores
    - Operation status and statistics

Dependencies:
    - FAISS for vector operations
    - NumPy for vector operations
"""

import os
import json
import logging
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import pickle

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

from .embedding_schema import get_embedding_key, parse_embedding_key, validate_embedding

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Manages vector database operations using FAISS.

    Provides a unified interface for FAISS-based vector storage.
    Handles indexing, searching, and metadata management with versioning support.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize vector store with configuration.

        Args:
            config: Configuration dictionary with vector store settings.
                   Expected structure:
                   {
                       "vector_store": {
                           "provider": "faiss",
                           "collection_name": "documents",
                           "dimension": 1536,
                           "faiss": {
                               "index_path": "./data/faiss_index",
                               "index_type": "IndexFlatL2"
                           }
                       }
                   }
        """
        if not FAISS_AVAILABLE:
            raise ImportError("FAISS is required for vector store functionality. Install with: pip install faiss-cpu")

        vector_config = config.get("vector_store", {})
        faiss_config = vector_config.get("faiss", {})

        self.collection_name = vector_config.get("collection_name", "documents")
        self.dimension = vector_config.get("dimension", 1536)
        self.index_path = faiss_config.get("index_path", "./data/faiss_index")
        self.index_type = faiss_config.get("index_type", "IndexFlatL2")

        # FAISS index and metadata
        self.index = None
        self.metadata = {}  # embedding_key -> metadata dict
        self.id_to_key = {}  # FAISS index ID -> embedding_key
        self.key_to_id = {}  # embedding_key -> FAISS index ID

        # Ensure data directory exists
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)

        logger.info(
            f"VectorStore initialized: collection={self.collection_name}, "
            f"dimension={self.dimension}, index_type={self.index_type}"
        )

    def initialize(self):
        """
        Initialize FAISS index and load existing data if available.
        """
        try:
            # Load existing index and metadata if available
            self._load_index()
            logger.info(f"VectorStore initialized with {len(self.metadata)} existing embeddings")
        except Exception as e:
            logger.warning(f"Failed to load existing index: {e}, creating new index")
            self._create_index()
            self.metadata = {}
            self.id_to_key = {}
            self.key_to_id = {}

    def _create_index(self):
        """Create a new FAISS index."""
        if self.index_type == "IndexFlatL2":
            self.index = faiss.IndexFlatL2(self.dimension)
        elif self.index_type == "IndexFlatIP":
            self.index = faiss.IndexFlatIP(self.dimension)
        elif self.index_type.startswith("IndexIVFFlat"):
            # IVF index requires training
            nlist = min(100, max(4, int(np.sqrt(1000))))  # Reasonable default
            quantizer = faiss.IndexFlatL2(self.dimension)
            self.index = faiss.IndexIVFFlat(quantizer, self.dimension, nlist)
        else:
            logger.warning(f"Unknown index type {self.index_type}, using IndexFlatL2")
            self.index = faiss.IndexFlatL2(self.dimension)

        logger.info(f"Created new FAISS index: {self.index_type}")

    def _load_index(self):
        """Load existing FAISS index and metadata."""
        index_file = f"{self.index_path}.index"
        metadata_file = f"{self.index_path}_metadata.json"

        if os.path.exists(index_file):
            self.index = faiss.read_index(index_file)
            logger.info(f"Loaded FAISS index from {index_file}")
        else:
            self._create_index()

        if os.path.exists(metadata_file):
            with open(metadata_file, 'r') as f:
                data = json.load(f)
                self.metadata = data.get("metadata", {})
                self.id_to_key = {int(k): v for k, v in data.get("id_to_key", {}).items()}
                self.key_to_id = {k: int(v) for k, v in data.get("key_to_id", {}).items()}
            logger.info(f"Loaded metadata for {len(self.metadata)} embeddings")
        else:
            self.metadata = {}
            self.id_to_key = {}
            self.key_to_id = {}

    def _save_index(self):
        """Save FAISS index and metadata to disk."""
        try:
            # Save FAISS index
            index_file = f"{self.index_path}.index"
            faiss.write_index(self.index, index_file)

            # Save metadata
            metadata_file = f"{self.index_path}_metadata.json"
            data = {
                "metadata": self.metadata,
                "id_to_key": self.id_to_key,
                "key_to_id": self.key_to_id,
                "last_updated": datetime.utcnow().isoformat()
            }
            with open(metadata_file, 'w') as f:
                json.dump(data, f, indent=2)

            logger.debug(f"Saved index and metadata to {self.index_path}")
        except Exception as e:
            logger.error(f"Failed to save index: {e}")

    def insert(self, embeddings: List[Dict[str, Any]], upsert: bool = True):
        """
        Insert embeddings into vector store.

        Args:
            embeddings: List of embedding dictionaries (from embedding_schema.create_embedding)
            upsert: Whether to update existing embeddings with same chunk_id and version

        Returns:
            Number of embeddings inserted/updated
        """
        if not embeddings:
            return 0

        vectors_to_add = []
        ids_to_add = []
        metadata_to_add = []

        for embedding in embeddings:
            # Validate embedding
            is_valid, error = validate_embedding(embedding)
            if not is_valid:
                logger.warning(f"Skipping invalid embedding: {error}")
                continue

            chunk_id = embedding["chunk_id"]
            version = embedding["version"]
            embedding_key = get_embedding_key(chunk_id, version)

            # Check if embedding already exists
            if embedding_key in self.key_to_id:
                if upsert:
                    # Update existing embedding
                    existing_id = self.key_to_id[embedding_key]
                    self._update_single_embedding(existing_id, embedding["embedding_vector"], embedding)
                    logger.debug(f"Updated existing embedding: {embedding_key}")
                else:
                    logger.warning(f"Embedding already exists, skipping: {embedding_key}")
                    continue
            else:
                # Add new embedding
                vectors_to_add.append(embedding["embedding_vector"])
                metadata_to_add.append(embedding)
                logger.debug(f"Adding new embedding: {embedding_key}")

        # Batch add new embeddings
        if vectors_to_add:
            vectors_array = np.array(vectors_to_add, dtype=np.float32)
            start_id = self.index.ntotal

            # Add to FAISS index
            self.index.add(vectors_array)

            # Update metadata mappings
            for i, embedding in enumerate(metadata_to_add):
                embedding_id = start_id + i
                chunk_id = embedding["chunk_id"]
                version = embedding["version"]
                embedding_key = get_embedding_key(chunk_id, version)

                self.id_to_key[embedding_id] = embedding_key
                self.key_to_id[embedding_key] = embedding_id
                self.metadata[embedding_key] = embedding

            # Train IVF index if needed
            if hasattr(self.index, 'is_trained') and not self.index.is_trained and self.index.ntotal > 0:
                logger.info("Training IVF index...")
                self.index.train(vectors_array)

            logger.info(f"Inserted {len(vectors_to_add)} new embeddings")

        self._save_index()
        return len(embeddings)

    def _update_single_embedding(self, embedding_id: int, vector: List[float], metadata: Dict[str, Any]):
        """Update a single embedding in the FAISS index."""
        # FAISS doesn't support direct updates, so we need to reconstruct the index
        # This is a limitation of FAISS - for production use, consider other vector stores
        logger.warning("FAISS doesn't support efficient updates. Reconstructing index...")

        # Get all current vectors and metadata
        all_vectors = []
        all_metadata = []

        for i in range(self.index.ntotal):
            if i == embedding_id:
                # Use new vector and metadata
                all_vectors.append(vector)
                all_metadata.append(metadata)
            else:
                # Keep existing
                key = self.id_to_key[i]
                existing_metadata = self.metadata[key]
                # Reconstruct vector from metadata (this is inefficient)
                # In practice, you'd want to store vectors separately
                all_vectors.append(existing_metadata["embedding_vector"])
                all_metadata.append(existing_metadata)

        # Reconstruct index
        self._create_index()
        if all_vectors:
            vectors_array = np.array(all_vectors, dtype=np.float32)
            self.index.add(vectors_array)

            # Rebuild mappings
            self.id_to_key = {}
            self.key_to_id = {}
            self.metadata = {}

            for i, meta in enumerate(all_metadata):
                chunk_id = meta["chunk_id"]
                version = meta["version"]
                embedding_key = get_embedding_key(chunk_id, version)

                self.id_to_key[i] = embedding_key
                self.key_to_id[embedding_key] = i
                self.metadata[embedding_key] = meta

    def search(
        self,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        version: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors.

        Args:
            query_vector: Query embedding vector
            top_k: Number of results to return
            filters: Optional metadata filters
            version: Optional version filter (defaults to "v1")

        Returns:
            List of search results with similarity scores and metadata
        """
        if self.index.ntotal == 0:
            return []

        query_array = np.array([query_vector], dtype=np.float32)

        # Search FAISS index
        distances, indices = self.index.search(query_array, min(top_k, self.index.ntotal))

        results = []
        for distance, idx in zip(distances[0], indices[0]):
            if idx == -1:  # No more results
                continue

            embedding_key = self.id_to_key.get(idx)
            if not embedding_key:
                logger.warning(f"No metadata found for index {idx}")
                continue

            metadata = self.metadata.get(embedding_key)
            if not metadata:
                logger.warning(f"No metadata found for key {embedding_key}")
                continue

            # Apply filters
            if filters and not self._matches_filters(metadata, filters):
                continue

            # Apply version filter
            if version and metadata.get("version") != version:
                continue

            result = {
                "embedding_id": metadata["embedding_id"],
                "chunk_id": metadata["chunk_id"],
                "version": metadata["version"],
                "score": float(distance),  # Convert numpy float to Python float
                "metadata": metadata
            }
            results.append(result)

        # Sort by score (ascending for L2 distance, lower is better)
        results.sort(key=lambda x: x["score"])

        return results[:top_k]

    def _matches_filters(self, metadata: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if metadata matches the given filters."""
        for key, value in filters.items():
            if key not in metadata:
                return False
            if metadata[key] != value:
                return False
        return True

    def delete(self, chunk_ids: List[str], version: Optional[str] = None):
        """
        Delete embeddings from vector store.

        Args:
            chunk_ids: List of chunk IDs to delete
            version: Optional version to delete (if None, deletes all versions)

        Returns:
            Number of embeddings deleted
        """
        keys_to_delete = []
        ids_to_delete = []

        for chunk_id in chunk_ids:
            if version:
                # Delete specific version
                embedding_key = get_embedding_key(chunk_id, version)
                if embedding_key in self.key_to_id:
                    keys_to_delete.append(embedding_key)
                    ids_to_delete.append(self.key_to_id[embedding_key])
            else:
                # Delete all versions for this chunk
                for key in list(self.key_to_id.keys()):
                    if key.startswith(f"{chunk_id}:"):
                        keys_to_delete.append(key)
                        ids_to_delete.append(self.key_to_id[key])

        if not ids_to_delete:
            return 0

        # FAISS doesn't support efficient deletion, so we need to reconstruct
        logger.warning("FAISS doesn't support efficient deletion. Reconstructing index...")

        # Get vectors and metadata to keep
        vectors_to_keep = []
        metadata_to_keep = []

        for i in range(self.index.ntotal):
            if i not in ids_to_delete:
                key = self.id_to_key[i]
                metadata = self.metadata[key]
                vectors_to_keep.append(metadata["embedding_vector"])
                metadata_to_keep.append(metadata)

        # Reconstruct index
        self._create_index()
        if vectors_to_keep:
            vectors_array = np.array(vectors_to_keep, dtype=np.float32)
            self.index.add(vectors_array)

            # Rebuild mappings
            self.id_to_key = {}
            self.key_to_id = {}
            self.metadata = {}

            for i, meta in enumerate(metadata_to_keep):
                chunk_id = meta["chunk_id"]
                version = meta["version"]
                embedding_key = get_embedding_key(chunk_id, version)

                self.id_to_key[i] = embedding_key
                self.key_to_id[embedding_key] = i
                self.metadata[embedding_key] = meta

        # Clean up deleted keys
        for key in keys_to_delete:
            self.metadata.pop(key, None)
            self.key_to_id.pop(key, None)

        self._save_index()
        logger.info(f"Deleted {len(keys_to_delete)} embeddings")
        return len(keys_to_delete)

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the vector store.

        Returns:
            Dictionary with store statistics
        """
        return {
            "total_embeddings": len(self.metadata),
            "index_size": self.index.ntotal if self.index else 0,
            "dimension": self.dimension,
            "index_type": self.index_type,
            "versions": list(set(m.get("version", "v1") for m in self.metadata.values())),
            "models": list(set(m.get("model") for m in self.metadata.values() if m.get("model")))
        }

    def list_versions(self, chunk_id: str) -> List[str]:
        """
        List all versions available for a chunk.

        Args:
            chunk_id: Chunk ID to check

        Returns:
            List of available versions
        """
        versions = []
        for key in self.key_to_id.keys():
            if key.startswith(f"{chunk_id}:"):
                try:
                    _, version = parse_embedding_key(key)
                    versions.append(version)
                except ValueError:
                    continue
        return sorted(versions)

