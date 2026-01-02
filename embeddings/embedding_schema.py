"""
Embedding Schema Definitions

Purpose:
    Defines the standardized embedding schema for processed embeddings.
    Ensures consistency across embedding operations and versioning.
"""

import uuid
from datetime import datetime
from typing import Dict, Optional, Any, Tuple
import logging

logger = logging.getLogger(__name__)


def create_embedding(
    chunk_id: str,
    embedding_vector: list,
    model: str,
    version: str = "v1",
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Create a standardized embedding dictionary.

    Args:
        chunk_id: Source chunk ID
        embedding_vector: Vector embedding (list of floats)
        model: Embedding model used (e.g., "text-embedding-3-small")
        version: Embedding version (e.g., "v1", "v2")
        metadata: Additional embedding-specific metadata

    Returns:
        Standardized embedding dictionary with schema:
        {
            "embedding_id": "uuid",
            "chunk_id": "...",
            "embedding_vector": [...],
            "model": "text-embedding-3-small",
            "version": "v1",
            "created_at": "ISO timestamp",
            "dimensions": 1536,
            "metadata": {...}
        }
    """
    embedding_id = str(uuid.uuid4())
    created_at = datetime.utcnow().isoformat()
    dimensions = len(embedding_vector)

    embedding = {
        "embedding_id": embedding_id,
        "chunk_id": chunk_id,
        "embedding_vector": embedding_vector,
        "model": model,
        "version": version,
        "created_at": created_at,
        "dimensions": dimensions,
        "metadata": metadata or {}
    }

    return embedding


def validate_embedding(embedding: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Validate an embedding against the schema.

    Args:
        embedding: Embedding dictionary to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    required_fields = ["embedding_id", "chunk_id", "embedding_vector", "model", "version", "created_at", "dimensions"]

    for field in required_fields:
        if field not in embedding:
            return False, f"Missing required field: {field}"

    if not isinstance(embedding["embedding_vector"], list):
        return False, "embedding_vector must be a list"

    if not all(isinstance(x, (int, float)) for x in embedding["embedding_vector"]):
        return False, "embedding_vector must contain only numbers"

    if embedding["dimensions"] != len(embedding["embedding_vector"]):
        return False, "dimensions must match embedding_vector length"

    if embedding["dimensions"] <= 0:
        return False, "dimensions must be positive"

    return True, None


def get_embedding_key(chunk_id: str, version: str = "v1") -> str:
    """
    Generate a unique key for an embedding based on chunk_id and version.

    Args:
        chunk_id: Source chunk ID
        version: Embedding version

    Returns:
        Unique key string for the embedding
    """
    return f"{chunk_id}:{version}"


def parse_embedding_key(key: str) -> Tuple[str, str]:
    """
    Parse an embedding key to extract chunk_id and version.

    Args:
        key: Embedding key (format: "chunk_id:version")

    Returns:
        Tuple of (chunk_id, version)

    Raises:
        ValueError: If key format is invalid
    """
    if ":" not in key:
        raise ValueError(f"Invalid embedding key format: {key}")

    parts = key.split(":", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid embedding key format: {key}")

    return parts[0], parts[1]
