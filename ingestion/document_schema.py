"""
Unified Document Schema

Purpose:
    Defines the standardized document schema for all ingested documents.
    Ensures consistency across different source types (PDF, email, etc.).
"""

import uuid
from datetime import datetime
from typing import Dict, Optional, Any, Tuple
import logging

logger = logging.getLogger(__name__)


def create_document(
    source: str,
    raw_text: str,
    author: Optional[str] = None,
    created_at: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Create a standardized document dictionary.
    
    Args:
        source: Document source type (e.g., "pdf", "email")
        raw_text: Extracted raw text content
        author: Document author (if available)
        created_at: Original creation timestamp (ISO format string)
        metadata: Additional source-specific metadata
        
    Returns:
        Standardized document dictionary with schema:
        {
            "doc_id": "uuid",
            "source": "pdf | email",
            "author": "...",
            "created_at": "...",
            "raw_text": "...",
            "ingested_at": "...",
            "metadata": {...}
        }
    """
    doc_id = str(uuid.uuid4())
    ingested_at = datetime.utcnow().isoformat()
    
    document = {
        "doc_id": doc_id,
        "source": source.lower(),
        "author": author or "",
        "created_at": created_at or ingested_at,
        "raw_text": raw_text,
        "ingested_at": ingested_at,
        "metadata": metadata or {}
    }
    
    return document


def validate_document(document: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """
    Validate a document against the schema.
    
    Args:
        document: Document dictionary to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    required_fields = ["doc_id", "source", "raw_text", "ingested_at"]
    
    for field in required_fields:
        if field not in document:
            return False, f"Missing required field: {field}"
    
    if not isinstance(document["raw_text"], str):
        return False, "raw_text must be a string"
    
    if document["source"] not in ["pdf", "email"]:
        return False, f"Invalid source type: {document['source']}"
    
    if not document["raw_text"].strip():
        logger.warning(f"Document {document.get('doc_id')} has empty raw_text")
    
    return True, None

