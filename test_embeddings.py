"""
Test script for embeddings module.

This script tests the embedding generation and vector storage functionality.
"""

import json
import yaml
import tempfile
import shutil
import os
from unittest.mock import patch, MagicMock
from embeddings import Embedder, VectorStore, create_embedding, validate_embedding, get_embedding_key
from ingestion import setup_logging


def test_embedding_schema():
    """Test embedding schema creation and validation."""
    print("\n" + "="*60)
    print("Testing Embedding Schema")
    print("="*60)

    # Test valid embedding creation
    embedding = create_embedding(
        chunk_id="chunk-001",
        embedding_vector=[0.1, 0.2, 0.3] * 512,  # 1536 dimensions
        model="text-embedding-3-small",
        version="v1"
    )

    print(f"Created embedding: {embedding['embedding_id']}")
    print(f"Model: {embedding['model']}")
    print(f"Version: {embedding['version']}")
    print(f"Dimensions: {embedding['dimensions']}")

    # Validate embedding
    is_valid, error = validate_embedding(embedding)
    if is_valid:
        print("✓ Embedding validation passed")
    else:
        print(f"✗ Embedding validation failed: {error}")
        return False

    # Test embedding key generation
    key = get_embedding_key("chunk-001", "v1")
    expected_key = "chunk-001:v1"
    if key == expected_key:
        print(f"✓ Embedding key generation: {key}")
    else:
        print(f"✗ Embedding key generation failed: {key} != {expected_key}")
        return False

    return True


def test_embedder_initialization():
    """Test embedder initialization with mock LangChain."""
    print("\n" + "="*60)
    print("Testing Embedder Initialization")
    print("="*60)

    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)

    setup_logging(config)

    # Mock LangChain to avoid requiring actual API keys
    with patch('embeddings.embedder.LANGCHAIN_AVAILABLE', True), \
         patch('embeddings.embedder.OpenAIEmbeddings') as mock_openai:

        # Mock the embedding model
        mock_instance = MagicMock()
        mock_instance.embed_query.return_value = [0.1] * 1536
        mock_openai.return_value = mock_instance

        try:
            embedder = Embedder(config)
            print("✓ Embedder initialized successfully"            print(f"  Provider: {embedder.provider}")
            print(f"  Model: {embedder.model}")
            print(f"  Dimensions: {embedder.dimensions}")
            return True
        except Exception as e:
            print(f"✗ Embedder initialization failed: {e}")
            return False


def test_vector_store():
    """Test vector store functionality."""
    print("\n" + "="*60)
    print("Testing Vector Store")
    print("="*60)

    # Create temporary directory for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        # Load config and modify for testing
        with open("config/config.yaml", 'r') as f:
            config = yaml.safe_load(f)

        # Override FAISS path for testing
        config["vector_store"]["faiss"]["index_path"] = os.path.join(temp_dir, "test_index")

        setup_logging(config)

        try:
            # Initialize vector store
            vector_store = VectorStore(config)
            vector_store.initialize()

            print("✓ VectorStore initialized")

            # Create test embeddings
            embeddings = [
                create_embedding(
                    chunk_id="chunk-001",
                    embedding_vector=[0.1] * 1536,
                    model="test-model",
                    version="v1"
                ),
                create_embedding(
                    chunk_id="chunk-002",
                    embedding_vector=[0.2] * 1536,
                    model="test-model",
                    version="v1"
                ),
                create_embedding(
                    chunk_id="chunk-001",
                    embedding_vector=[0.3] * 1536,
                    model="test-model",
                    version="v2"
                )
            ]

            # Test insertion
            inserted = vector_store.insert(embeddings)
            print(f"✓ Inserted {inserted} embeddings")

            # Test search
            query_vector = [0.1] * 1536
            results = vector_store.search(query_vector, top_k=3)
            print(f"✓ Search returned {len(results)} results")

            if results:
                print(f"  Top result score: {results[0]['score']:.4f}")
                print(f"  Top result chunk_id: {results[0]['chunk_id']}")

            # Test versioning
            versions = vector_store.list_versions("chunk-001")
            print(f"✓ Versions for chunk-001: {versions}")

            # Test deletion
            deleted = vector_store.delete(["chunk-002"])
            print(f"✓ Deleted {deleted} embeddings")

            # Test stats
            stats = vector_store.get_stats()
            print(f"✓ Vector store stats: {json.dumps(stats, indent=2)}")

            return True

        except Exception as e:
            print(f"✗ Vector store test failed: {e}")
            import traceback
            traceback.print_exc()
            return False


def test_end_to_end_embeddings():
    """Test end-to-end embedding pipeline with mocking."""
    print("\n" + "="*60)
    print("Testing End-to-End Embeddings")
    print("="*60)

    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)

    setup_logging(config)

    # Mock LangChain and create temporary directory
    with tempfile.TemporaryDirectory() as temp_dir, \
         patch('embeddings.embedder.LANGCHAIN_AVAILABLE', True), \
         patch('embeddings.embedder.OpenAIEmbeddings') as mock_openai:

        # Mock the embedding model
        mock_instance = MagicMock()
        mock_instance.embed_query.side_effect = lambda text: [0.1] * 1536
        mock_instance.embed_documents.side_effect = lambda texts: [[0.1] * 1536] * len(texts)
        mock_openai.return_value = mock_instance

        # Override FAISS path
        config["vector_store"]["faiss"]["index_path"] = os.path.join(temp_dir, "test_index")

        try:
            # Initialize components
            embedder = Embedder(config)
            vector_store = VectorStore(config)
            vector_store.initialize()

            print("✓ Components initialized")

            # Test data
            chunk_ids = ["chunk-001", "chunk-002"]
            texts = ["This is test content one.", "This is test content two."]
            version = "test-v1"

            # Generate embeddings
            embedding_objects = embedder.create_embedding_objects(
                chunk_ids=chunk_ids,
                texts=texts,
                version=version
            )

            print(f"✓ Generated {len(embedding_objects)} embedding objects")

            # Store embeddings
            inserted = vector_store.insert(embedding_objects)
            print(f"✓ Stored {inserted} embeddings")

            # Search for similar content
            query_text = "This is similar test content."
            query_embedding = embedder.embed(query_text)
            results = vector_store.search(query_embedding, top_k=2)

            print(f"✓ Search returned {len(results)} results")
            for i, result in enumerate(results, 1):
                print(f"  Result {i}: chunk={result['chunk_id']}, score={result['score']:.4f}")

            return True

        except Exception as e:
            print(f"✗ End-to-end test failed: {e}")
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AI-Ready Data Platform - Embeddings Module Tests")
    print("="*60)

    results = []

    # Test embedding schema
    results.append(("Embedding Schema", test_embedding_schema()))

    # Test embedder initialization
    results.append(("Embedder Initialization", test_embedder_initialization()))

    # Test vector store
    results.append(("Vector Store", test_vector_store()))

    # Test end-to-end
    results.append(("End-to-End Embeddings", test_end_to_end_embeddings()))

    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name}: {status}")

    all_passed = all(result[1] for result in results)
    print(f"\nOverall: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")

