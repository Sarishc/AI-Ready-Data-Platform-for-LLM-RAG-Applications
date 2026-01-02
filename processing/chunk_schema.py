"""
Chunk Schema Definitions

Purpose:
    Defines the standardized chunk schema for processed text chunks.
    Ensures consistency across chunking operations.
"""

import uuid
from typing import Dict, Optional, Any, Tuple
import logging

logger = logging.getLogger(__name__)


def create_chunk(
    doc_id: str,
    chunk_text: str,
    chunk_index: int,
    token_count: int,
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Create a standardized chunk dictionary.
    
    Args:
        doc_id: Source document ID
        chunk_text: Text content of the chunk
        chunk_index: Index of chunk within document (0-based)
        token_count: Number of tokens in the chunk
        metadata: Additional chunk-specific metadata
        
    Returns:
        Standardized chunk dictionary with schema:
        {
            "chunk_id": "uuid",
            "doc_id": "...",
            "chunk_text": "...",
            "chunk_index": 3,
            "token_count": 412,
            "metadata": {...}
        }
    """
    chunk_id = str(uuid.uuid4())
    
    chunk = {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "chunk_text": chunk_text,
        "chunk_index": chunk_index,
        "token_count": token_count,
        "metadata": metadata or {}
    }
    
    return chunk


def validate_chunk(chunk: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Validate a chunk against the schema.
    
    Args:
        chunk: Chunk dictionary to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    required_fields = ["chunk_id", "doc_id", "chunk_text", "chunk_index", "token_count"]
    
    for field in required_fields:
        if field not in chunk:
            return False, f"Missing required field: {field}"
    
    if not isinstance(chunk["chunk_text"], str):
        return False, "chunk_text must be a string"
    
    if not isinstance(chunk["chunk_index"], int):
        return False, "chunk_index must be an integer"
    
    if not isinstance(chunk["token_count"], int):
        return False, "token_count must be an integer"
    
    if chunk["token_count"] < 0:
        return False, "token_count must be non-negative"
    
    if not chunk["chunk_text"].strip():
        logger.warning(f"Chunk {chunk.get('chunk_id')} has empty chunk_text")
    
    return True, None

