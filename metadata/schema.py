"""
Data Schema Definitions

Purpose:
    Defines standardized data structures and validation schemas for metadata storage.

Responsibilities:
    - Define document schema (structure, required fields, types)
    - Define chunk schema (structure, relationships)
    - Define embedding schema (structure, metadata)
    - Validate data against schemas
    - Version schemas for evolution over time
    - Generate database table schemas

Input:
    - Raw data objects from various stages

Output:
    - Validated data objects conforming to schemas
    - Schema validation errors
    - Database table definitions

Dependencies:
    - Built-in Python types and datetime
"""

import re
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class DocumentRecord:
    """Database record for document metadata."""
    doc_id: str
    source: str
    author: str
    created_at: str
    ingested_at: str
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    page_count: Optional[int] = None
    title: Optional[str] = None
    content_hash: Optional[str] = None
    processing_status: str = "ingested"


@dataclass
class ChunkRecord:
    """Database record for chunk metadata."""
    chunk_id: str
    doc_id: str
    chunk_index: int
    chunk_text: str
    token_count: int
    char_count: int
    created_at: str
    text_hash: str
    processing_status: str = "chunked"


@dataclass
class EmbeddingRecord:
    """Database record for embedding metadata."""
    embedding_id: str
    chunk_id: str
    model: str
    version: str
    dimensions: int
    created_at: str
    faiss_index: Optional[int] = None
    processing_status: str = "embedded"


@dataclass
class TransformationRecord:
    """Database record for transformation tracking."""
    transformation_id: str
    entity_type: str  # "document", "chunk", "embedding"
    entity_id: str
    operation: str  # "ingest", "clean", "chunk", "embed"
    timestamp: str
    parameters: Dict[str, Any]
    result_status: str  # "success", "error", "warning"
    error_message: Optional[str] = None


class DocumentSchema:
    """
    Schema definition and validation for document objects.

    Ensures consistent structure across all document types
    regardless of source.
    """

    REQUIRED_FIELDS = ["doc_id", "source", "raw_text", "ingested_at"]
    VALID_SOURCES = ["pdf", "email", "text", "api", "database"]

    @staticmethod
    def validate(document: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Validate document against schema.

        Args:
            document: Document dictionary to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required fields
        for field in DocumentSchema.REQUIRED_FIELDS:
            if field not in document:
                return False, f"Missing required field: {field}"

        # Validate source
        if document["source"] not in DocumentSchema.VALID_SOURCES:
            return False, f"Invalid source: {document['source']}. Must be one of {DocumentSchema.VALID_SOURCES}"

        # Validate text content
        if not isinstance(document["raw_text"], str):
            return False, "raw_text must be a string"

        if not document["raw_text"].strip():
            return False, "raw_text cannot be empty"

        # Validate timestamps
        if not DocumentSchema._is_valid_iso_timestamp(document["ingested_at"]):
            return False, "ingested_at must be a valid ISO timestamp"

        if "created_at" in document and not DocumentSchema._is_valid_iso_timestamp(document["created_at"]):
            return False, "created_at must be a valid ISO timestamp"

        return True, None

    @staticmethod
    def to_record(document: Dict[str, Any]) -> DocumentRecord:
        """
        Convert document dictionary to database record.

        Args:
            document: Document dictionary

        Returns:
            DocumentRecord for database storage
        """
        import hashlib
        content_hash = hashlib.sha256(document["raw_text"].encode()).hexdigest()

        return DocumentRecord(
            doc_id=document["doc_id"],
            source=document["source"],
            author=document.get("author", ""),
            created_at=document.get("created_at", document["ingested_at"]),
            ingested_at=document["ingested_at"],
            file_path=document.get("metadata", {}).get("file_path"),
            file_size=document.get("metadata", {}).get("file_size"),
            page_count=document.get("metadata", {}).get("page_count"),
            title=document.get("metadata", {}).get("title"),
            content_hash=content_hash,
            processing_status="ingested"
        )

    @staticmethod
    def _is_valid_iso_timestamp(timestamp: str) -> bool:
        """Check if string is a valid ISO timestamp."""
        try:
            datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return True
        except (ValueError, AttributeError):
            return False


class ChunkSchema:
    """
    Schema definition and validation for chunk objects.

    Ensures chunks have required fields and proper structure
    for embedding and retrieval.
    """

    REQUIRED_FIELDS = ["chunk_id", "doc_id", "chunk_text", "chunk_index", "token_count"]

    @staticmethod
    def validate(chunk: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Validate chunk against schema.

        Args:
            chunk: Chunk dictionary to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required fields
        for field in ChunkSchema.REQUIRED_FIELDS:
            if field not in chunk:
                return False, f"Missing required field: {field}"

        # Validate types and values
        if not isinstance(chunk["chunk_text"], str):
            return False, "chunk_text must be a string"

        if not isinstance(chunk["chunk_index"], int):
            return False, "chunk_index must be an integer"

        if not isinstance(chunk["token_count"], int):
            return False, "token_count must be an integer"

        if chunk["token_count"] < 0:
            return False, "token_count must be non-negative"

        if chunk["chunk_index"] < 0:
            return False, "chunk_index must be non-negative"

        if not chunk["chunk_text"].strip():
            return False, "chunk_text cannot be empty"

        return True, None

    @staticmethod
    def to_record(chunk: Dict[str, Any]) -> ChunkRecord:
        """
        Convert chunk dictionary to database record.

        Args:
            chunk: Chunk dictionary

        Returns:
            ChunkRecord for database storage
        """
        import hashlib
        text_hash = hashlib.sha256(chunk["chunk_text"].encode()).hexdigest()

        return ChunkRecord(
            chunk_id=chunk["chunk_id"],
            doc_id=chunk["doc_id"],
            chunk_index=chunk["chunk_index"],
            chunk_text=chunk["chunk_text"],
            token_count=chunk["token_count"],
            char_count=len(chunk["chunk_text"]),
            created_at=datetime.utcnow().isoformat(),
            text_hash=text_hash,
            processing_status="chunked"
        )


class EmbeddingSchema:
    """
    Schema definition and validation for embedding objects.

    Ensures embeddings have required fields and proper structure
    for vector storage and retrieval.
    """

    REQUIRED_FIELDS = ["embedding_id", "chunk_id", "embedding_vector", "model", "version", "dimensions"]

    @staticmethod
    def validate(embedding: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Validate embedding against schema.

        Args:
            embedding: Embedding dictionary to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check required fields
        for field in EmbeddingSchema.REQUIRED_FIELDS:
            if field not in embedding:
                return False, f"Missing required field: {field}"

        # Validate embedding vector
        if not isinstance(embedding["embedding_vector"], list):
            return False, "embedding_vector must be a list"

        if not all(isinstance(x, (int, float)) for x in embedding["embedding_vector"]):
            return False, "embedding_vector must contain only numbers"

        if len(embedding["embedding_vector"]) != embedding["dimensions"]:
            return False, f"embedding_vector length ({len(embedding['embedding_vector'])}) must match dimensions ({embedding['dimensions']})"

        if embedding["dimensions"] <= 0:
            return False, "dimensions must be positive"

        # Validate model and version
        if not embedding["model"] or not embedding["version"]:
            return False, "model and version cannot be empty"

        return True, None

    @staticmethod
    def to_record(embedding: Dict[str, Any]) -> EmbeddingRecord:
        """
        Convert embedding dictionary to database record.

        Args:
            embedding: Embedding dictionary

        Returns:
            EmbeddingRecord for database storage
        """
        return EmbeddingRecord(
            embedding_id=embedding["embedding_id"],
            chunk_id=embedding["chunk_id"],
            model=embedding["model"],
            version=embedding["version"],
            dimensions=embedding["dimensions"],
            created_at=embedding.get("created_at", datetime.utcnow().isoformat()),
            faiss_index=None,  # Will be set by vector store
            processing_status="embedded"
        )


class DatabaseSchema:
    """
    Database table definitions and schema management.
    """

    @staticmethod
    def get_create_table_statements() -> Dict[str, str]:
        """
        Get SQL statements to create all required tables.

        Returns:
            Dictionary mapping table names to CREATE TABLE statements
        """
        return {
            "documents": """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    author TEXT,
                    created_at TEXT NOT NULL,
                    ingested_at TEXT NOT NULL,
                    file_path TEXT,
                    file_size INTEGER,
                    page_count INTEGER,
                    title TEXT,
                    content_hash TEXT,
                    processing_status TEXT DEFAULT 'ingested',
                    created_timestamp REAL,
                    updated_timestamp REAL
                );
            """,
            "chunks": """
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    chunk_text TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    char_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    text_hash TEXT,
                    processing_status TEXT DEFAULT 'chunked',
                    created_timestamp REAL,
                    updated_timestamp REAL,
                    FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
                );
            """,
            "embeddings": """
                CREATE TABLE IF NOT EXISTS embeddings (
                    embedding_id TEXT PRIMARY KEY,
                    chunk_id TEXT NOT NULL,
                    model TEXT NOT NULL,
                    version TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    faiss_index INTEGER,
                    processing_status TEXT DEFAULT 'embedded',
                    created_timestamp REAL,
                    updated_timestamp REAL,
                    FOREIGN KEY (chunk_id) REFERENCES chunks(chunk_id) ON DELETE CASCADE
                );
            """,
            "transformations": """
                CREATE TABLE IF NOT EXISTS transformations (
                    transformation_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    parameters TEXT NOT NULL,
                    result_status TEXT NOT NULL,
                    error_message TEXT,
                    created_timestamp REAL
                );
            """,
            "indices": """
                CREATE TABLE IF NOT EXISTS indices (
                    name TEXT PRIMARY KEY,
                    description TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """
        }

    @staticmethod
    def get_create_index_statements() -> List[str]:
        """
        Get SQL statements to create useful indexes.

        Returns:
            List of CREATE INDEX statements
        """
        return [
            "CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(doc_id);",
            "CREATE INDEX IF NOT EXISTS idx_chunks_chunk_index ON chunks(chunk_index);",
            "CREATE INDEX IF NOT EXISTS idx_embeddings_chunk_id ON embeddings(chunk_id);",
            "CREATE INDEX IF NOT EXISTS idx_embeddings_model ON embeddings(model);",
            "CREATE INDEX IF NOT EXISTS idx_embeddings_version ON embeddings(version);",
            "CREATE INDEX IF NOT EXISTS idx_transformations_entity_id ON transformations(entity_id);",
            "CREATE INDEX IF NOT EXISTS idx_transformations_operation ON transformations(operation);",
            "CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);",
            "CREATE INDEX IF NOT EXISTS idx_documents_created_at ON documents(created_at);",
        ]

