"""
Data Lineage Tracking

Purpose:
    Tracks data provenance and transformation history through the pipeline using SQLite.

Responsibilities:
    - Record data source and ingestion timestamp
    - Track transformations applied to data
    - Maintain relationships between documents, chunks, and embeddings
    - Support querying lineage (where did this data come from?)
    - Enable data deletion and updates with proper cascading
    - Audit trail for compliance and debugging
    - Enable tracing embeddings back to source documents

Input:
    - Data objects at each pipeline stage
    - Transformation metadata

Output:
    - Lineage records linking data across stages
    - Query results showing data provenance

Dependencies:
    - SQLite for metadata storage
    - Schema definitions for data validation
"""

import sqlite3
import json
import os
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from contextlib import contextmanager

from .schema import (
    DocumentSchema, ChunkSchema, EmbeddingSchema, DatabaseSchema,
    DocumentRecord, ChunkRecord, EmbeddingRecord, TransformationRecord
)

logger = logging.getLogger(__name__)


class LineageTracker:
    """
    Tracks data lineage through the processing pipeline using SQLite.

    Maintains relationships between source documents,
    processed chunks, and embeddings for traceability and debugging.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize lineage tracker with configuration.

        Args:
            config: Configuration dictionary with storage settings.
                   Expected structure:
                   {
                       "metadata": {
                           "lineage": {
                               "storage": "sqlite",
                               "database_path": "./data/lineage.db"
                           }
                       }
                   }
        """
        lineage_config = config.get("metadata", {}).get("lineage", {})
        self.storage_type = lineage_config.get("storage", "sqlite")
        self.database_path = lineage_config.get("database_path", "./data/lineage.db")

        # Ensure data directory exists
        os.makedirs(os.path.dirname(self.database_path), exist_ok=True)

        # In-memory option for testing
        self.use_memory = self.database_path == ":memory:"

        # Initialize database
        self._initialize_database()

        logger.info(f"LineageTracker initialized: storage={self.storage_type}, path={self.database_path}")

    @contextmanager
    def _get_connection(self):
        """Get database connection with proper cleanup."""
        if self.use_memory:
            conn = sqlite3.connect(":memory:")
        else:
            conn = sqlite3.connect(self.database_path)

        conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = sqlite3.Row

        try:
            yield conn
        finally:
            conn.close()

    def _initialize_database(self):
        """Initialize database tables and indexes."""
        with self._get_connection() as conn:
            # Create tables
            for table_name, create_stmt in DatabaseSchema.get_create_table_statements().items():
                conn.execute(create_stmt)

            # Create indexes
            for index_stmt in DatabaseSchema.get_create_index_statements():
                conn.execute(index_stmt)

            conn.commit()

        logger.info("Database schema initialized")

    def record_document(self, document: Dict[str, Any]) -> bool:
        """
        Record document ingestion in the lineage database.

        Args:
            document: Document dictionary from ingestion

        Returns:
            True if successful, False otherwise
        """
        try:
            # Validate document
            is_valid, error = DocumentSchema.validate(document)
            if not is_valid:
                logger.error(f"Document validation failed: {error}")
                return False

            # Convert to record
            record = DocumentSchema.to_record(document)

            with self._get_connection() as conn:
                # Insert document
                conn.execute("""
                    INSERT OR REPLACE INTO documents
                    (doc_id, source, author, created_at, ingested_at, file_path,
                     file_size, page_count, title, content_hash, processing_status,
                     created_timestamp, updated_timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    record.doc_id, record.source, record.author, record.created_at,
                    record.ingested_at, record.file_path, record.file_size,
                    record.page_count, record.title, record.content_hash,
                    record.processing_status,
                    datetime.utcnow().timestamp(), datetime.utcnow().timestamp()
                ))

                # Record transformation
                self._record_transformation(conn, "document", record.doc_id, "ingest",
                                          {"source": record.source}, "success")

                conn.commit()

            logger.info(f"Recorded document: {record.doc_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to record document {document.get('doc_id', 'unknown')}: {e}")
            return False

    def record_chunks(self, document_id: str, chunks: List[Dict[str, Any]], transformations: Dict[str, Any]) -> bool:
        """
        Record chunk processing in the lineage database.

        Args:
            document_id: Source document ID
            chunks: List of chunk dictionaries from processing
            transformations: Transformation metadata

        Returns:
            True if successful, False otherwise
        """
        try:
            chunk_ids = []

            with self._get_connection() as conn:
                for chunk in chunks:
                    # Validate chunk
                    is_valid, error = ChunkSchema.validate(chunk)
                    if not is_valid:
                        logger.error(f"Chunk validation failed: {error}")
                        continue

                    # Convert to record
                    record = ChunkSchema.to_record(chunk)

                    # Insert chunk
                    conn.execute("""
                        INSERT OR REPLACE INTO chunks
                        (chunk_id, doc_id, chunk_index, chunk_text, token_count,
                         char_count, created_at, text_hash, processing_status,
                         created_timestamp, updated_timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record.chunk_id, record.doc_id, record.chunk_index,
                        record.chunk_text, record.token_count, record.char_count,
                        record.created_at, record.text_hash, record.processing_status,
                        datetime.utcnow().timestamp(), datetime.utcnow().timestamp()
                    ))

                    chunk_ids.append(record.chunk_id)

                # Record transformation
                self._record_transformation(conn, "document", document_id, "chunk",
                                          {"chunk_count": len(chunk_ids), **transformations}, "success")

                conn.commit()

            logger.info(f"Recorded {len(chunk_ids)} chunks for document: {document_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to record chunks for document {document_id}: {e}")
            return False

    def record_embeddings(self, embeddings: List[Dict[str, Any]]) -> bool:
        """
        Record embedding generation in the lineage database.

        Args:
            embeddings: List of embedding dictionaries from embedding generation

        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                for embedding in embeddings:
                    # Validate embedding
                    is_valid, error = EmbeddingSchema.validate(embedding)
                    if not is_valid:
                        logger.error(f"Embedding validation failed: {error}")
                        continue

                    # Convert to record
                    record = EmbeddingSchema.to_record(embedding)

                    # Insert embedding
                    conn.execute("""
                        INSERT OR REPLACE INTO embeddings
                        (embedding_id, chunk_id, model, version, dimensions,
                         created_at, faiss_index, processing_status,
                         created_timestamp, updated_timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        record.embedding_id, record.chunk_id, record.model,
                        record.version, record.dimensions, record.created_at,
                        record.faiss_index, record.processing_status,
                        datetime.utcnow().timestamp(), datetime.utcnow().timestamp()
                    ))

                    # Record transformation
                    self._record_transformation(conn, "chunk", record.chunk_id, "embed",
                                              {"model": record.model, "version": record.version}, "success")

                conn.commit()

            logger.info(f"Recorded {len(embeddings)} embeddings")
            return True

        except Exception as e:
            logger.error(f"Failed to record embeddings: {e}")
            return False

    def update_faiss_indices(self, embedding_to_index: Dict[str, int]) -> bool:
        """
        Update FAISS index mappings for embeddings.

        Args:
            embedding_to_index: Mapping of embedding_id to FAISS index

        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                for embedding_id, faiss_index in embedding_to_index.items():
                    conn.execute("""
                        UPDATE embeddings
                        SET faiss_index = ?, updated_timestamp = ?
                        WHERE embedding_id = ?
                    """, (faiss_index, datetime.utcnow().timestamp(), embedding_id))

                conn.commit()

            logger.info(f"Updated FAISS indices for {len(embedding_to_index)} embeddings")
            return True

        except Exception as e:
            logger.error(f"Failed to update FAISS indices: {e}")
            return False

    def _record_transformation(self, conn: sqlite3.Connection, entity_type: str, entity_id: str,
                             operation: str, parameters: Dict[str, Any], result_status: str,
                             error_message: Optional[str] = None):
        """Record a transformation event."""
        import uuid
        transformation_id = str(uuid.uuid4())

        conn.execute("""
            INSERT INTO transformations
            (transformation_id, entity_type, entity_id, operation, timestamp,
             parameters, result_status, error_message, created_timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            transformation_id, entity_type, entity_id, operation,
            datetime.utcnow().isoformat(), json.dumps(parameters),
            result_status, error_message, datetime.utcnow().timestamp()
        ))

    def get_lineage(self, entity_id: str, entity_type: str) -> Dict[str, Any]:
        """
        Get complete lineage information for an entity.

        Args:
            entity_id: Entity identifier
            entity_type: Type of entity ("document", "chunk", "embedding")

        Returns:
            Dictionary with complete lineage information
        """
        try:
            with self._get_connection() as conn:
                if entity_type == "document":
                    return self._get_document_lineage(conn, entity_id)
                elif entity_type == "chunk":
                    return self._get_chunk_lineage(conn, entity_id)
                elif entity_type == "embedding":
                    return self._get_embedding_lineage(conn, entity_id)
                else:
                    return {"error": f"Unknown entity type: {entity_type}"}

        except Exception as e:
            logger.error(f"Failed to get lineage for {entity_type} {entity_id}: {e}")
            return {"error": str(e)}

    def _get_document_lineage(self, conn: sqlite3.Connection, doc_id: str) -> Dict[str, Any]:
        """Get lineage for a document."""
        # Get document info
        doc_row = conn.execute("""
            SELECT * FROM documents WHERE doc_id = ?
        """, (doc_id,)).fetchone()

        if not doc_row:
            return {"error": f"Document not found: {doc_id}"}

        # Get chunks
        chunk_rows = conn.execute("""
            SELECT * FROM chunks WHERE doc_id = ? ORDER BY chunk_index
        """, (doc_id,)).fetchall()

        # Get embeddings for chunks
        chunk_lineage = []
        for chunk_row in chunk_rows:
            chunk_id = chunk_row["chunk_id"]
            embedding_rows = conn.execute("""
                SELECT * FROM embeddings WHERE chunk_id = ? ORDER BY created_at
            """, (chunk_id,)).fetchall()

            chunk_lineage.append({
                "chunk_id": chunk_id,
                "chunk_index": chunk_row["chunk_index"],
                "token_count": chunk_row["token_count"],
                "created_at": chunk_row["created_at"],
                "embeddings": [{
                    "embedding_id": emb["embedding_id"],
                    "model": emb["model"],
                    "version": emb["version"],
                    "dimensions": emb["dimensions"],
                    "created_at": emb["created_at"],
                    "faiss_index": emb["faiss_index"]
                } for emb in embedding_rows]
            })

        # Get transformations
        transformation_rows = conn.execute("""
            SELECT * FROM transformations
            WHERE (entity_type = 'document' AND entity_id = ?)
               OR (entity_type = 'chunk' AND entity_id IN (SELECT chunk_id FROM chunks WHERE doc_id = ?))
            ORDER BY timestamp
        """, (doc_id, doc_id)).fetchall()

        return {
            "document": dict(doc_row),
            "chunks": chunk_lineage,
            "transformations": [dict(row) for row in transformation_rows],
            "summary": {
                "total_chunks": len(chunk_lineage),
                "total_embeddings": sum(len(chunk["embeddings"]) for chunk in chunk_lineage),
                "embedding_models": list(set(
                    emb["model"] for chunk in chunk_lineage
                    for emb in chunk["embeddings"]
                )),
                "embedding_versions": list(set(
                    emb["version"] for chunk in chunk_lineage
                    for emb in chunk["embeddings"]
                ))
            }
        }

    def _get_chunk_lineage(self, conn: sqlite3.Connection, chunk_id: str) -> Dict[str, Any]:
        """Get lineage for a chunk."""
        # Get chunk info
        chunk_row = conn.execute("""
            SELECT * FROM chunks WHERE chunk_id = ?
        """, (chunk_id,)).fetchone()

        if not chunk_row:
            return {"error": f"Chunk not found: {chunk_id}"}

        # Get document info
        doc_row = conn.execute("""
            SELECT * FROM documents WHERE doc_id = ?
        """, (chunk_row["doc_id"],)).fetchone()

        # Get embeddings
        embedding_rows = conn.execute("""
            SELECT * FROM embeddings WHERE chunk_id = ? ORDER BY created_at
        """, (chunk_id,)).fetchall()

        # Get transformations
        transformation_rows = conn.execute("""
            SELECT * FROM transformations
            WHERE (entity_type = 'chunk' AND entity_id = ?)
               OR (entity_type = 'document' AND entity_id = ?)
            ORDER BY timestamp
        """, (chunk_id, chunk_row["doc_id"])).fetchall()

        return {
            "chunk": dict(chunk_row),
            "document": dict(doc_row) if doc_row else None,
            "embeddings": [dict(row) for row in embedding_rows],
            "transformations": [dict(row) for row in transformation_rows]
        }

    def _get_embedding_lineage(self, conn: sqlite3.Connection, embedding_id: str) -> Dict[str, Any]:
        """Get lineage for an embedding."""
        # Get embedding info
        embedding_row = conn.execute("""
            SELECT * FROM embeddings WHERE embedding_id = ?
        """, (embedding_id,)).fetchone()

        if not embedding_row:
            return {"error": f"Embedding not found: {embedding_id}"}

        # Get chunk info
        chunk_row = conn.execute("""
            SELECT * FROM chunks WHERE chunk_id = ?
        """, (embedding_row["chunk_id"],)).fetchone()

        # Get document info
        doc_row = None
        if chunk_row:
            doc_row = conn.execute("""
                SELECT * FROM documents WHERE doc_id = ?
            """, (chunk_row["doc_id"],)).fetchone()

        # Get transformations
        transformation_rows = conn.execute("""
            SELECT * FROM transformations
            WHERE entity_id IN (?, ?, ?)
            ORDER BY timestamp
        """, (embedding_id, embedding_row["chunk_id"], chunk_row["doc_id"] if chunk_row else "")).fetchall()

        return {
            "embedding": dict(embedding_row),
            "chunk": dict(chunk_row) if chunk_row else None,
            "document": dict(doc_row) if doc_row else None,
            "transformations": [dict(row) for row in transformation_rows]
        }

    def trace_to_source(self, embedding_id: str) -> Dict[str, Any]:
        """
        Trace an embedding back to its source document.

        This is the key debugging function for RAG errors.

        Args:
            embedding_id: Embedding identifier

        Returns:
            Complete trace from embedding to source document
        """
        lineage = self.get_lineage(embedding_id, "embedding")

        if "error" in lineage:
            return lineage

        # Extract key information for debugging
        trace = {
            "embedding_id": embedding_id,
            "chunk_id": lineage.get("chunk", {}).get("chunk_id"),
            "document_id": lineage.get("document", {}).get("doc_id"),
            "trace": []
        }

        # Build chronological trace
        transformations = lineage.get("transformations", [])
        transformations.sort(key=lambda x: x.get("timestamp", ""))

        for trans in transformations:
            trace["trace"].append({
                "timestamp": trans.get("timestamp"),
                "operation": trans.get("operation"),
                "entity_type": trans.get("entity_type"),
                "entity_id": trans.get("entity_id"),
                "status": trans.get("result_status"),
                "parameters": json.loads(trans.get("parameters", "{}")),
                "error": trans.get("error_message")
            })

        # Add final state information
        if lineage.get("document"):
            trace["source_info"] = {
                "source": lineage["document"].get("source"),
                "file_path": lineage["document"].get("file_path"),
                "author": lineage["document"].get("author"),
                "created_at": lineage["document"].get("created_at")
            }

        if lineage.get("chunk"):
            trace["chunk_info"] = {
                "chunk_index": lineage["chunk"].get("chunk_index"),
                "token_count": lineage["chunk"].get("token_count"),
                "text_preview": lineage["chunk"].get("chunk_text", "")[:100] + "..."
            }

        if lineage.get("embedding"):
            trace["embedding_info"] = {
                "model": lineage["embedding"].get("model"),
                "version": lineage["embedding"].get("version"),
                "dimensions": lineage["embedding"].get("dimensions"),
                "faiss_index": lineage["embedding"].get("faiss_index")
            }

        return trace

    def delete_lineage(self, document_id: str, cascade: bool = True) -> bool:
        """
        Delete lineage records for a document.

        Args:
            document_id: Document identifier
            cascade: Whether to cascade deletion to related entities

        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                if cascade:
                    # Delete in reverse dependency order (due to foreign keys)
                    # Transformations will be deleted automatically by CASCADE

                    # Delete embeddings for chunks of this document
                    conn.execute("""
                        DELETE FROM embeddings
                        WHERE chunk_id IN (
                            SELECT chunk_id FROM chunks WHERE doc_id = ?
                        )
                    """, (document_id,))

                    # Delete chunks
                    conn.execute("DELETE FROM chunks WHERE doc_id = ?", (document_id,))

                    # Delete document
                    conn.execute("DELETE FROM documents WHERE doc_id = ?", (document_id,))

                else:
                    # Only delete document, chunks and embeddings remain
                    conn.execute("DELETE FROM documents WHERE doc_id = ?", (document_id,))

                conn.commit()

            logger.info(f"Deleted lineage for document: {document_id} (cascade={cascade})")
            return True

        except Exception as e:
            logger.error(f"Failed to delete lineage for document {document_id}: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dictionary with database statistics
        """
        try:
            with self._get_connection() as conn:
                stats = {}

                # Count records in each table
                for table in ["documents", "chunks", "embeddings", "transformations"]:
                    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    stats[f"{table}_count"] = count

                # Get embedding model and version distribution
                model_counts = conn.execute("""
                    SELECT model, version, COUNT(*) as count
                    FROM embeddings
                    GROUP BY model, version
                    ORDER BY count DESC
                """).fetchall()

                stats["embedding_models"] = [
                    {"model": row["model"], "version": row["version"], "count": row["count"]}
                    for row in model_counts
                ]

                # Get source distribution
                source_counts = conn.execute("""
                    SELECT source, COUNT(*) as count
                    FROM documents
                    GROUP BY source
                    ORDER BY count DESC
                """).fetchall()

                stats["document_sources"] = [
                    {"source": row["source"], "count": row["count"]}
                    for row in source_counts
                ]

                return stats

        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {"error": str(e)}

    def search_transformations(self, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Search transformations with filters.

        Args:
            filters: Dictionary of filter criteria
                    (entity_type, entity_id, operation, result_status, etc.)

        Returns:
            List of matching transformation records
        """
        try:
            with self._get_connection() as conn:
                query = "SELECT * FROM transformations WHERE 1=1"
                params = []

                for key, value in filters.items():
                    if key in ["entity_type", "entity_id", "operation", "result_status"]:
                        query += f" AND {key} = ?"
                        params.append(value)

                if "start_date" in filters:
                    query += " AND timestamp >= ?"
                    params.append(filters["start_date"])

                if "end_date" in filters:
                    query += " AND timestamp <= ?"
                    params.append(filters["end_date"])

                query += " ORDER BY timestamp DESC"

                rows = conn.execute(query, params).fetchall()
                return [dict(row) for row in rows]

        except Exception as e:
            logger.error(f"Failed to search transformations: {e}")
            return []

