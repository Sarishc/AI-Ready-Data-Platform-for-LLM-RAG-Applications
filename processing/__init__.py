"""
Processing Module

This module handles data cleaning, normalization, and chunking.

Architecture:
- Cleaner: Removes noise, normalizes text, handles encoding issues
- Chunker: Splits documents into optimal chunks for embedding
- Processing is stateless and idempotent for reproducibility
"""

from .cleaner import TextCleaner
from .chunker import DocumentChunker
from .chunk_schema import create_chunk, validate_chunk
from .token_counter import TokenCounter, get_token_counter

__all__ = [
    "TextCleaner",
    "DocumentChunker",
    "create_chunk",
    "validate_chunk",
    "TokenCounter",
    "get_token_counter",
]

