"""
Test script for metadata module.

This script tests the schema validation, lineage tracking, and metadata store functionality.
"""

import json
import yaml
import tempfile
import os
from metadata import (
    DocumentSchema, ChunkSchema, EmbeddingSchema,
    LineageTracker, MetadataStore
)
from ingestion import setup_logging


def test_schema_validation():
    """Test schema validation functionality."""
    print("\n" + "="*60)
    print("Testing Schema Validation")
    print("="*60)

    # Test document schema
    print("\n1. Document Schema Validation:")

    # Valid document
    valid_doc = {
        "doc_id": "test-doc-001",
        "source": "pdf",
        "raw_text": "This is test content.",
        "ingested_at": "2024-01-15T10:30:00Z"
    }
    is_valid, error = DocumentSchema.validate(valid_doc)
    if is_valid:
        print("✓ Valid document accepted")
    else:
        print(f"✗ Valid document rejected: {error}")
        return False

    # Invalid document (missing required field)
    invalid_doc = {
        "source": "pdf",
        "raw_text": "This is test content."
    }
    is_valid, error = DocumentSchema.validate(invalid_doc)
    if not is_valid:
        print("✓ Invalid document correctly rejected")
    else:
        print("✗ Invalid document incorrectly accepted")
        return False

    # Test chunk schema
    print("\n2. Chunk Schema Validation:")

    # Valid chunk
    valid_chunk = {
        "chunk_id": "chunk-001",
        "doc_id": "test-doc-001",
        "chunk_text": "This is chunk content.",
        "chunk_index": 0,
        "token_count": 5
    }
    is_valid, error = ChunkSchema.validate(valid_chunk)
    if is_valid:
        print("✓ Valid chunk accepted")
    else:
        print(f"✗ Valid chunk rejected: {error}")
        return False

    # Test embedding schema
    print("\n3. Embedding Schema Validation:")

    # Valid embedding
    valid_embedding = {
        "embedding_id": "emb-001",
        "chunk_id": "chunk-001",
        "embedding_vector": [0.1, 0.2, 0.3],
        "model": "test-model",
        "version": "v1",
        "dimensions": 3
    }
    is_valid, error = EmbeddingSchema.validate(valid_embedding)
    if is_valid:
        print("✓ Valid embedding accepted")
    else:
        print(f"✗ Valid embedding rejected: {error}")
        return False

    return True


def test_lineage_tracker():
    """Test lineage tracker functionality."""
    print("\n" + "="*60)
    print("Testing Lineage Tracker")
    print("="*60)

    # Create temporary database for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "test_lineage.db")

        # Load config and override database path
        with open("config/config.yaml", 'r') as f:
            config = yaml.safe_load(f)

        config["metadata"]["lineage"]["database_path"] = db_path
        setup_logging(config)

        try:
            # Initialize lineage tracker
            tracker = LineageTracker(config)

            # Test document recording
            print("\n1. Document Recording:")
            doc = {
                "doc_id": "test-doc-001",
                "source": "pdf",
                "raw_text": "This is test document content.",
                "ingested_at": "2024-01-15T10:30:00Z",
                "metadata": {"file_path": "/test/doc.pdf"}
            }
            success = tracker.record_document(doc)
            if success:
                print("✓ Document recorded")
            else:
                print("✗ Document recording failed")
                return False

            # Test chunk recording
            print("\n2. Chunk Recording:")
            chunks = [
                {
                    "chunk_id": "chunk-001",
                    "doc_id": "test-doc-001",
                    "chunk_text": "This is chunk one.",
                    "chunk_index": 0,
                    "token_count": 4
                },
                {
                    "chunk_id": "chunk-002",
                    "doc_id": "test-doc-001",
                    "chunk_text": "This is chunk two.",
                    "chunk_index": 1,
                    "token_count": 4
                }
            ]
            success = tracker.record_chunks("test-doc-001", chunks, {"cleaning": "applied"})
            if success:
                print("✓ Chunks recorded")
            else:
                print("✗ Chunk recording failed")
                return False

            # Test embedding recording
            print("\n3. Embedding Recording:")
            embeddings = [
                {
                    "embedding_id": "emb-001",
                    "chunk_id": "chunk-001",
                    "embedding_vector": [0.1, 0.2, 0.3, 0.4],
                    "model": "test-model",
                    "version": "v1",
                    "dimensions": 4,
                    "created_at": "2024-01-15T11:00:00Z"
                }
            ]
            success = tracker.record_embeddings(embeddings)
            if success:
                print("✓ Embeddings recorded")
            else:
                print("✗ Embedding recording failed")
                return False

            # Test lineage retrieval
            print("\n4. Lineage Retrieval:")

            # Get document lineage
            doc_lineage = tracker.get_lineage("test-doc-001", "document")
            if "document" in doc_lineage and len(doc_lineage.get("chunks", [])) == 2:
                print("✓ Document lineage retrieved")
            else:
                print("✗ Document lineage retrieval failed")
                return False

            # Get embedding lineage
            emb_lineage = tracker.get_lineage("emb-001", "embedding")
            if "embedding" in emb_lineage and emb_lineage["chunk"]["chunk_id"] == "chunk-001":
                print("✓ Embedding lineage retrieved")
            else:
                print("✗ Embedding lineage retrieval failed")
                return False

            # Test trace to source
            print("\n5. Trace to Source:")
            trace = tracker.trace_to_source("emb-001")
            if (trace.get("embedding_id") == "emb-001" and
                trace.get("document_id") == "test-doc-001"):
                print("✓ Trace to source successful")
                print(f"  Trace steps: {len(trace.get('trace', []))}")
            else:
                print("✗ Trace to source failed")
                return False

            # Test statistics
            print("\n6. Statistics:")
            stats = tracker.get_statistics()
            if (stats.get("documents_count") == 1 and
                stats.get("chunks_count") == 2 and
                stats.get("embeddings_count") == 1):
                print("✓ Statistics correct")
                print(f"  Documents: {stats['documents_count']}")
                print(f"  Chunks: {stats['chunks_count']}")
                print(f"  Embeddings: {stats['embeddings_count']}")
            else:
                print(f"✗ Statistics incorrect: {stats}")
                return False

            return True

        except Exception as e:
            print(f"✗ Lineage tracker test failed: {e}")
            import traceback
            traceback.print_exc()
            return False


def test_metadata_store():
    """Test metadata store high-level interface."""
    print("\n" + "="*60)
    print("Testing Metadata Store")
    print("="*60)

    # Create temporary database for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "test_metadata.db")

        # Load config and override database path
        with open("config/config.yaml", 'r') as f:
            config = yaml.safe_load(f)

        config["metadata"]["lineage"]["database_path"] = db_path
        setup_logging(config)

        try:
            # Initialize metadata store
            store = MetadataStore(config)

            # Test storing document
            print("\n1. Storing Document:")
            doc = {
                "doc_id": "store-test-doc",
                "source": "email",
                "raw_text": "This is a test email content.",
                "ingested_at": "2024-01-15T10:30:00Z"
            }
            success, error = store.store_document(doc)
            if success:
                print("✓ Document stored")
            else:
                print(f"✗ Document storage failed: {error}")
                return False

            # Test retrieving document
            retrieved_doc = store.get_document("store-test-doc")
            if retrieved_doc and retrieved_doc["doc_id"] == "store-test-doc":
                print("✓ Document retrieved")
            else:
                print("✗ Document retrieval failed")
                return False

            # Test storing chunks
            print("\n2. Storing Chunks:")
            chunks = [
                {
                    "chunk_id": "store-chunk-1",
                    "doc_id": "store-test-doc",
                    "chunk_text": "This is chunk content.",
                    "chunk_index": 0,
                    "token_count": 4
                }
            ]
            success, error = store.store_chunks("store-test-doc", chunks)
            if success:
                print("✓ Chunks stored")
            else:
                print(f"✗ Chunk storage failed: {error}")
                return False

            # Test lineage tracing
            print("\n3. Lineage Tracing:")
            lineage = store.get_lineage("store-test-doc", "document")
            if "document" in lineage and len(lineage.get("chunks", [])) == 1:
                print("✓ Lineage tracing successful")
            else:
                print("✗ Lineage tracing failed")
                return False

            # Test statistics
            print("\n4. Statistics:")
            stats = store.get_statistics()
            if stats.get("documents_count") == 1:
                print("✓ Statistics working")
            else:
                print(f"✗ Statistics failed: {stats}")
                return False

            return True

        except Exception as e:
            print(f"✗ Metadata store test failed: {e}")
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AI-Ready Data Platform - Metadata Module Tests")
    print("="*60)

    results = []

    # Test schema validation
    results.append(("Schema Validation", test_schema_validation()))

    # Test lineage tracker
    results.append(("Lineage Tracker", test_lineage_tracker()))

    # Test metadata store
    results.append(("Metadata Store", test_metadata_store()))

    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name}: {status}")

    all_passed = all(result[1] for result in results)
    print(f"\nOverall: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")

