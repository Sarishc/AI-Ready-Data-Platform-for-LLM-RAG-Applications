"""
Metadata Store Manager

Purpose:
    High-level interface for metadata storage and retrieval operations.
    Integrates lineage tracking with schema validation and CRUD operations.

Responsibilities:
    - Provide unified interface for storing and retrieving metadata
    - Handle batch operations efficiently
    - Integrate with lineage tracking for provenance
    - Support querying and debugging operations
    - Manage database connections and transactions

Input:
    - Data objects (documents, chunks, embeddings)
    - Query parameters and filters

Output:
    - Stored/retrieved metadata objects
    - Query results and statistics
    - Lineage traces for debugging

Dependencies:
    - LineageTracker for database operations
    - Schema classes for validation
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from .lineage import LineageTracker
from .schema import DocumentSchema, ChunkSchema, EmbeddingSchema

logger = logging.getLogger(__name__)


class MetadataStore:
    """
    High-level metadata store manager.

    Provides a unified interface for all metadata operations,
    integrating schema validation, lineage tracking, and CRUD operations.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize metadata store with configuration.

        Args:
            config: Configuration dictionary with metadata settings
        """
        self.lineage_tracker = LineageTracker(config)
        logger.info("MetadataStore initialized")

    def store_document(self, document: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Store a document in the metadata store.

        Args:
            document: Document dictionary from ingestion

        Returns:
            Tuple of (success, error_message)
        """
        try:
            success = self.lineage_tracker.record_document(document)
            if success:
                logger.info(f"Stored document: {document.get('doc_id', 'unknown')}")
                return True, None
            else:
                return False, "Failed to store document"
        except Exception as e:
            error_msg = f"Error storing document: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def store_chunks(self, document_id: str, chunks: List[Dict[str, Any]],
                    transformations: Optional[Dict[str, Any]] = None) -> Tuple[bool, Optional[str]]:
        """
        Store chunks for a document in the metadata store.

        Args:
            document_id: Source document ID
            chunks: List of chunk dictionaries from processing
            transformations: Optional transformation metadata

        Returns:
            Tuple of (success, error_message)
        """
        try:
            success = self.lineage_tracker.record_chunks(
                document_id, chunks, transformations or {}
            )
            if success:
                logger.info(f"Stored {len(chunks)} chunks for document: {document_id}")
                return True, None
            else:
                return False, "Failed to store chunks"
        except Exception as e:
            error_msg = f"Error storing chunks: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def store_embeddings(self, embeddings: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
        """
        Store embeddings in the metadata store.

        Args:
            embeddings: List of embedding dictionaries

        Returns:
            Tuple of (success, error_message)
        """
        try:
            success = self.lineage_tracker.record_embeddings(embeddings)
            if success:
                logger.info(f"Stored {len(embeddings)} embeddings")
                return True, None
            else:
                return False, "Failed to store embeddings"
        except Exception as e:
            error_msg = f"Error storing embeddings: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def update_faiss_indices(self, embedding_to_index: Dict[str, int]) -> Tuple[bool, Optional[str]]:
        """
        Update FAISS index mappings.

        Args:
            embedding_to_index: Mapping of embedding_id to FAISS index

        Returns:
            Tuple of (success, error_message)
        """
        try:
            success = self.lineage_tracker.update_faiss_indices(embedding_to_index)
            if success:
                logger.info(f"Updated FAISS indices for {len(embedding_to_index)} embeddings")
                return True, None
            else:
                return False, "Failed to update FAISS indices"
        except Exception as e:
            error_msg = f"Error updating FAISS indices: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """
        Get document metadata.

        Args:
            doc_id: Document ID

        Returns:
            Document metadata dictionary, or None if not found
        """
        lineage = self.lineage_tracker.get_lineage(doc_id, "document")
        if "error" in lineage:
            logger.warning(f"Document not found: {doc_id}")
            return None
        return lineage.get("document")

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Get chunk metadata.

        Args:
            chunk_id: Chunk ID

        Returns:
            Chunk metadata dictionary, or None if not found
        """
        lineage = self.lineage_tracker.get_lineage(chunk_id, "chunk")
        if "error" in lineage:
            logger.warning(f"Chunk not found: {chunk_id}")
            return None
        return lineage.get("chunk")

    def get_embedding(self, embedding_id: str) -> Optional[Dict[str, Any]]:
        """
        Get embedding metadata.

        Args:
            embedding_id: Embedding ID

        Returns:
            Embedding metadata dictionary, or None if not found
        """
        lineage = self.lineage_tracker.get_lineage(embedding_id, "embedding")
        if "error" in lineage:
            logger.warning(f"Embedding not found: {embedding_id}")
            return None
        return lineage.get("embedding")

    def get_document_chunks(self, doc_id: str) -> List[Dict[str, Any]]:
        """
        Get all chunks for a document.

        Args:
            doc_id: Document ID

        Returns:
            List of chunk metadata dictionaries
        """
        lineage = self.lineage_tracker.get_lineage(doc_id, "document")
        if "error" in lineage:
            logger.warning(f"Document not found: {doc_id}")
            return []
        return lineage.get("chunks", [])

    def get_chunk_embeddings(self, chunk_id: str) -> List[Dict[str, Any]]:
        """
        Get all embeddings for a chunk.

        Args:
            chunk_id: Chunk ID

        Returns:
            List of embedding metadata dictionaries
        """
        lineage = self.lineage_tracker.get_lineage(chunk_id, "chunk")
        if "error" in lineage:
            logger.warning(f"Chunk not found: {chunk_id}")
            return []
        return lineage.get("embeddings", [])

    def trace_embedding_to_source(self, embedding_id: str) -> Dict[str, Any]:
        """
        Trace an embedding back to its source document.

        This is the key debugging function for RAG errors.

        Args:
            embedding_id: Embedding ID

        Returns:
            Complete trace information for debugging
        """
        return self.lineage_tracker.trace_to_source(embedding_id)

    def get_lineage(self, entity_id: str, entity_type: str) -> Dict[str, Any]:
        """
        Get complete lineage information for any entity.

        Args:
            entity_id: Entity identifier
            entity_type: Type of entity ("document", "chunk", "embedding")

        Returns:
            Complete lineage information
        """
        return self.lineage_tracker.get_lineage(entity_id, entity_type)

    def delete_document(self, doc_id: str, cascade: bool = True) -> Tuple[bool, Optional[str]]:
        """
        Delete document and optionally related entities.

        Args:
            doc_id: Document ID
            cascade: Whether to cascade deletion to chunks and embeddings

        Returns:
            Tuple of (success, error_message)
        """
        try:
            success = self.lineage_tracker.delete_lineage(doc_id, cascade)
            if success:
                logger.info(f"Deleted document: {doc_id} (cascade={cascade})")
                return True, None
            else:
                return False, "Failed to delete document"
        except Exception as e:
            error_msg = f"Error deleting document: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def search_documents(self, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Search documents with filters.

        Args:
            filters: Dictionary of filter criteria
                    (source, author, created_after, created_before, etc.)

        Returns:
            List of matching document metadata
        """
        # This would require additional query methods in LineageTracker
        # For now, return empty list
        logger.warning("Document search not yet implemented")
        return []

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get metadata store statistics.

        Returns:
            Dictionary with comprehensive statistics
        """
        return self.lineage_tracker.get_statistics()

    def validate_data_quality(self) -> Dict[str, Any]:
        """
        Validate data quality and referential integrity.

        Returns:
            Dictionary with validation results
        """
        try:
            stats = self.get_statistics()

            validation = {
                "timestamp": datetime.utcnow().isoformat(),
                "overall_status": "healthy",
                "issues": [],
                "statistics": stats
            }

            # Check for orphaned records
            # This would require additional queries in LineageTracker

            # Check for data consistency
            if stats.get("chunks_count", 0) > 0 and stats.get("documents_count", 0) == 0:
                validation["issues"].append("Found chunks without corresponding documents")
                validation["overall_status"] = "warning"

            if stats.get("embeddings_count", 0) > 0 and stats.get("chunks_count", 0) == 0:
                validation["issues"].append("Found embeddings without corresponding chunks")
                validation["overall_status"] = "warning"

            # Check for missing transformations
            # Additional validation logic could go here

            return validation

        except Exception as e:
            logger.error(f"Error validating data quality: {e}")
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "overall_status": "error",
                "error": str(e)
            }

    def backup_metadata(self, backup_path: str) -> Tuple[bool, Optional[str]]:
        """
        Create a backup of the metadata database.

        Args:
            backup_path: Path to save the backup

        Returns:
            Tuple of (success, error_message)
        """
        try:
            import shutil
            if self.lineage_tracker.database_path != ":memory:":
                shutil.copy2(self.lineage_tracker.database_path, backup_path)
                logger.info(f"Metadata backup created: {backup_path}")
                return True, None
            else:
                return False, "Cannot backup in-memory database"
        except Exception as e:
            error_msg = f"Error creating backup: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

    def export_lineage_report(self, doc_id: str, output_path: str) -> Tuple[bool, Optional[str]]:
        """
        Export a detailed lineage report for a document.

        Args:
            doc_id: Document ID
            output_path: Path to save the report (JSON format)

        Returns:
            Tuple of (success, error_message)
        """
        try:
            import json

            lineage = self.get_lineage(doc_id, "document")
            if "error" in lineage:
                return False, f"Document not found: {doc_id}"

            # Add report metadata
            report = {
                "report_type": "document_lineage",
                "generated_at": datetime.utcnow().isoformat(),
                "document_id": doc_id,
                "data": lineage
            }

            with open(output_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)

            logger.info(f"Lineage report exported: {output_path}")
            return True, None

        except Exception as e:
            error_msg = f"Error exporting lineage report: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
