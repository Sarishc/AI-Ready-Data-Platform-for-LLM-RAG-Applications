"""
Metadata Module

This module manages data schema definitions and lineage tracking.

Architecture:
- Schema: Defines data structures and validation rules
- Lineage: Tracks data provenance and transformation history
- MetadataStore: High-level interface for metadata operations
"""

from .schema import (
    DocumentSchema, ChunkSchema, EmbeddingSchema, DatabaseSchema,
    DocumentRecord, ChunkRecord, EmbeddingRecord, TransformationRecord
)
from .lineage import LineageTracker
from .metadata_store import MetadataStore

__all__ = [
    # Schema classes
    "DocumentSchema",
    "ChunkSchema",
    "EmbeddingSchema",
    "DatabaseSchema",
    "DocumentRecord",
    "ChunkRecord",
    "EmbeddingRecord",
    "TransformationRecord",

    # Lineage tracking
    "LineageTracker",

    # High-level interface
    "MetadataStore",
]