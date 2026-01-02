"""
Example Usage of Metadata Module

This script demonstrates how to use the metadata store for lineage tracking and debugging.
"""

import yaml
import tempfile
import os
from metadata import MetadataStore
from ingestion import setup_logging


def load_config(config_path: str = "config/config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def example_metadata_operations():
    """Example: Basic metadata store operations."""
    print("\n=== Metadata Store Operations Example ===\n")

    config = load_config()
    setup_logging(config)

    # Create temporary database for this example
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "example_metadata.db")
        config["metadata"]["lineage"]["database_path"] = db_path

        # Initialize metadata store
        store = MetadataStore(config)
        print("✓ Metadata store initialized")

        # Store a document
        print("\n1. Storing Document:")
        doc = {
            "doc_id": "example-doc-001",
            "source": "pdf",
            "author": "John Doe",
            "raw_text": "This is a sample document with some content for testing.",
            "ingested_at": "2024-01-15T10:30:00Z",
            "metadata": {
                "file_path": "/docs/sample.pdf",
                "file_size": 245760,
                "title": "Sample Document"
            }
        }

        success, error = store.store_document(doc)
        if success:
            print(f"✓ Document stored: {doc['doc_id']}")
        else:
            print(f"✗ Failed to store document: {error}")
            return

        # Store chunks
        print("\n2. Storing Chunks:")
        chunks = [
            {
                "chunk_id": "chunk-001",
                "doc_id": "example-doc-001",
                "chunk_text": "This is a sample document",
                "chunk_index": 0,
                "token_count": 5
            },
            {
                "chunk_id": "chunk-002",
                "doc_id": "example-doc-001",
                "chunk_text": "with some content for testing.",
                "chunk_index": 1,
                "token_count": 5
            }
        ]

        success, error = store.store_chunks("example-doc-001", chunks,
                                          {"cleaning": "whitespace_removed"})
        if success:
            print(f"✓ {len(chunks)} chunks stored")
        else:
            print(f"✗ Failed to store chunks: {error}")
            return

        # Store embeddings
        print("\n3. Storing Embeddings:")
        embeddings = [
            {
                "embedding_id": "emb-001",
                "chunk_id": "chunk-001",
                "embedding_vector": [0.1, 0.2, 0.3, 0.4, 0.5] * 384,  # 1920 dimensions
                "model": "text-embedding-3-small",
                "version": "v1",
                "dimensions": 1920,
                "created_at": "2024-01-15T11:00:00Z"
            },
            {
                "embedding_id": "emb-002",
                "chunk_id": "chunk-002",
                "embedding_vector": [0.2, 0.3, 0.4, 0.5, 0.6] * 384,  # 1920 dimensions
                "model": "text-embedding-3-small",
                "version": "v1",
                "dimensions": 1920,
                "created_at": "2024-01-15T11:00:00Z"
            }
        ]

        success, error = store.store_embeddings(embeddings)
        if success:
            print(f"✓ {len(embeddings)} embeddings stored")
        else:
            print(f"✗ Failed to store embeddings: {error}")
            return


def example_lineage_queries():
    """Example: Querying lineage information."""
    print("\n=== Lineage Querying Example ===\n")

    config = load_config()
    setup_logging(config)

    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "example_lineage.db")
        config["metadata"]["lineage"]["database_path"] = db_path

        # Initialize and populate store
        store = MetadataStore(config)

        # Quick setup with sample data
        doc = {
            "doc_id": "lineage-doc-001",
            "source": "pdf",
            "raw_text": "Sample document content.",
            "ingested_at": "2024-01-15T10:30:00Z"
        }
        store.store_document(doc)

        chunks = [{
            "chunk_id": "lineage-chunk-001",
            "doc_id": "lineage-doc-001",
            "chunk_text": "Sample document content.",
            "chunk_index": 0,
            "token_count": 4
        }]
        store.store_chunks("lineage-doc-001", chunks)

        embeddings = [{
            "embedding_id": "lineage-emb-001",
            "chunk_id": "lineage-chunk-001",
            "embedding_vector": [0.1] * 1536,
            "model": "text-embedding-3-small",
            "version": "v1",
            "dimensions": 1536
        }]
        store.store_embeddings(embeddings)

        print("✓ Sample data populated")

        # Query document lineage
        print("\n1. Document Lineage:")
        doc_lineage = store.get_lineage("lineage-doc-001", "document")
        if "document" in doc_lineage:
            print(f"✓ Document: {doc_lineage['document']['doc_id']}")
            print(f"  Source: {doc_lineage['document']['source']}")
            print(f"  Chunks: {len(doc_lineage.get('chunks', []))}")
            print(f"  Transformations: {len(doc_lineage.get('transformations', []))}")
        else:
            print("✗ Document lineage not found")

        # Query embedding lineage
        print("\n2. Embedding Lineage:")
        emb_lineage = store.get_lineage("lineage-emb-001", "embedding")
        if "embedding" in emb_lineage:
            print(f"✓ Embedding: {emb_lineage['embedding']['embedding_id']}")
            print(f"  Model: {emb_lineage['embedding']['model']}")
            print(f"  Chunk: {emb_lineage['chunk']['chunk_id']}")
            print(f"  Document: {emb_lineage['document']['doc_id']}")
        else:
            print("✗ Embedding lineage not found")

        # Get statistics
        print("\n3. Store Statistics:")
        stats = store.get_statistics()
        print(f"✓ Documents: {stats.get('documents_count', 0)}")
        print(f"  Chunks: {stats.get('chunks_count', 0)}")
        print(f"  Embeddings: {stats.get('embeddings_count', 0)}")
        print(f"  Transformations: {stats.get('transformations_count', 0)}")


def example_debugging_trace():
    """Example: Tracing embeddings back to source documents."""
    print("\n=== Debugging Trace Example ===\n")

    config = load_config()
    setup_logging(config)

    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "example_trace.db")
        config["metadata"]["lineage"]["database_path"] = db_path

        # Initialize and populate store
        store = MetadataStore(config)

        # Create a complex trace scenario
        doc = {
            "doc_id": "trace-doc-001",
            "source": "email",
            "author": "jane.smith@company.com",
            "raw_text": "Subject: Quarterly Report\n\nDear Team,\n\nPlease find attached the Q4 report.\n\nBest,\nJane",
            "ingested_at": "2024-01-15T09:00:00Z",
            "metadata": {"subject": "Quarterly Report", "sender": "jane.smith@company.com"}
        }
        store.store_document(doc)

        chunks = [
            {
                "chunk_id": "trace-chunk-001",
                "doc_id": "trace-doc-001",
                "chunk_text": "Subject: Quarterly Report Dear Team, Please find attached the Q4 report.",
                "chunk_index": 0,
                "token_count": 12
            },
            {
                "chunk_id": "trace-chunk-002",
                "doc_id": "trace-doc-001",
                "chunk_text": "Best, Jane",
                "chunk_index": 1,
                "token_count": 2
            }
        ]
        store.store_chunks("trace-doc-001", chunks, {"cleaning": "email_headers_removed"})

        embeddings = [
            {
                "embedding_id": "trace-emb-001",
                "chunk_id": "trace-chunk-001",
                "embedding_vector": [0.1] * 1536,
                "model": "text-embedding-3-small",
                "version": "v1",
                "dimensions": 1536
            },
            {
                "embedding_id": "trace-emb-002",
                "chunk_id": "trace-chunk-002",
                "embedding_vector": [0.2] * 1536,
                "model": "text-embedding-3-small",
                "version": "v1",
                "dimensions": 1536
            }
        ]
        store.store_embeddings(embeddings)

        print("✓ Complex trace scenario set up")

        # Trace embedding back to source
        print("\n1. Tracing Embedding to Source:")
        trace = store.trace_embedding_to_source("trace-emb-001")

        if "error" not in trace:
            print(f"✓ Trace successful for embedding: {trace['embedding_id']}")
            print(f"  Chunk ID: {trace['chunk_id']}")
            print(f"  Document ID: {trace['document_id']}")
            print(f"  Source: {trace['source_info']['source']}")
            print(f"  Author: {trace['source_info']['author']}")
            print(f"  Trace steps: {len(trace['trace'])}")

            print("\n  Processing Timeline:")
            for step in trace['trace'][:3]:  # Show first 3 steps
                print(f"    {step['timestamp'][:19]}: {step['operation']} ({step['entity_type']})")

            print(f"\n  Final Content: {trace['chunk_info']['text_preview']}")
        else:
            print(f"✗ Trace failed: {trace['error']}")

        # Export lineage report
        print("\n2. Exporting Lineage Report:")
        report_path = os.path.join(temp_dir, "lineage_report.json")
        success, error = store.export_lineage_report("trace-doc-001", report_path)
        if success:
            print(f"✓ Lineage report exported to: {report_path}")
        else:
            print(f"✗ Report export failed: {error}")


if __name__ == "__main__":
    print("AI-Ready Data Platform - Metadata Examples")
    print("=" * 50)

    # Uncomment to run examples
    example_metadata_operations()
    example_lineage_queries()
    example_debugging_trace()

