"""
Example Usage of Embeddings Module

This script demonstrates how to use the embedding generation and vector storage.
"""

import yaml
import tempfile
import os
from embeddings import Embedder, VectorStore, create_embedding
from ingestion import setup_logging


def load_config(config_path: str = "config/config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def example_embedding_generation():
    """Example: Generate embeddings from text."""
    print("\n=== Embedding Generation Example ===\n")

    config = load_config()
    setup_logging(config)

    # This example uses mocking to avoid requiring API keys
    # In real usage, you would have actual API keys configured

    print("Note: This example uses mocked embeddings for demonstration.")
    print("To use real embeddings, configure API keys in config.yaml\n")

    # Mock the embedding model for demonstration
    from unittest.mock import patch, MagicMock

    with patch('embeddings.embedder.LANGCHAIN_AVAILABLE', True), \
         patch('embeddings.embedder.OpenAIEmbeddings') as mock_openai:

        # Mock the embedding model
        mock_instance = MagicMock()
        mock_instance.embed_query.side_effect = lambda text: [0.1] * 1536
        mock_instance.embed_documents.side_effect = lambda texts: [[0.1] * 1536] * len(texts)
        mock_openai.return_value = mock_instance

        embedder = Embedder(config)

        # Example texts
        texts = [
            "This is a sample document about artificial intelligence.",
            "Machine learning is a subset of AI that focuses on algorithms.",
            "Vector databases are used to store and search embeddings.",
            "Retrieval-augmented generation combines search with generation."
        ]

        print("Generating embeddings for sample texts...")

        # Generate individual embeddings
        embeddings = embedder.embed_batch(texts)
        print(f"✓ Generated {len(embeddings)} embeddings")
        print(f"  Each embedding has {len(embeddings[0])} dimensions")

        # Generate embedding objects
        chunk_ids = [f"chunk-{i+1:03d}" for i in range(len(texts))]
        embedding_objects = embedder.create_embedding_objects(
            chunk_ids=chunk_ids,
            texts=texts,
            version="v1"
        )

        print(f"✓ Created {len(embedding_objects)} embedding objects")
        for obj in embedding_objects[:2]:  # Show first 2
            print(f"  {obj['chunk_id']}: {obj['model']} ({obj['dimensions']}D)")


def example_vector_storage():
    """Example: Store and search embeddings."""
    print("\n=== Vector Storage Example ===\n")

    config = load_config()
    setup_logging(config)

    # Create temporary directory for this example
    with tempfile.TemporaryDirectory() as temp_dir:
        # Override FAISS path for this example
        config["vector_store"]["faiss"]["index_path"] = os.path.join(temp_dir, "example_index")

        # Mock the embedding model
        from unittest.mock import patch, MagicMock

        with patch('embeddings.embedder.LANGCHAIN_AVAILABLE', True), \
             patch('embeddings.embedder.OpenAIEmbeddings') as mock_openai:

            mock_instance = MagicMock()
            mock_instance.embed_query.side_effect = lambda text: [0.1] * 1536
            mock_instance.embed_documents.side_effect = lambda texts: [[0.1] * 1536] * len(texts)
            mock_openai.return_value = mock_instance

            # Initialize components
            embedder = Embedder(config)
            vector_store = VectorStore(config)
            vector_store.initialize()

            print("✓ Components initialized")

            # Sample data
            documents = [
                {
                    "chunk_id": "chunk-001",
                    "text": "Artificial intelligence is transforming industries.",
                    "version": "v1"
                },
                {
                    "chunk_id": "chunk-002",
                    "text": "Machine learning algorithms learn from data.",
                    "version": "v1"
                },
                {
                    "chunk_id": "chunk-003",
                    "text": "Vector databases enable semantic search.",
                    "version": "v1"
                }
            ]

            # Generate embeddings
            embedding_objects = []
            for doc in documents:
                embedding_obj = create_embedding(
                    chunk_id=doc["chunk_id"],
                    embedding_vector=embedder.embed(doc["text"]),
                    model=embedder.model,
                    version=doc["version"]
                )
                embedding_objects.append(embedding_obj)

            print(f"✓ Generated {len(embedding_objects)} embeddings")

            # Store embeddings
            inserted = vector_store.insert(embedding_objects)
            print(f"✓ Stored {inserted} embeddings in vector store")

            # Search for similar content
            query_text = "How does AI work with data?"
            query_embedding = embedder.embed(query_text)

            results = vector_store.search(query_embedding, top_k=3)
            print(f"\n✓ Search results for: '{query_text}'")
            print(f"  Found {len(results)} similar documents:")

            for i, result in enumerate(results, 1):
                print(f"  {i}. {result['chunk_id']} (score: {result['score']:.4f})")
                print(f"     Version: {result['version']}")

            # Show versioning support
            print("
✓ Versioning support:")
            versions = vector_store.list_versions("chunk-001")
            print(f"  Available versions for chunk-001: {versions}")

            # Show statistics
            stats = vector_store.get_stats()
            print("
✓ Vector store statistics:"            print(f"  Total embeddings: {stats['total_embeddings']}")
            print(f"  Dimensions: {stats['dimension']}")
            print(f"  Index type: {stats['index_type']}")


def example_versioning():
    """Example: Demonstrate embedding versioning."""
    print("\n=== Embedding Versioning Example ===\n")

    config = load_config()
    setup_logging(config)

    with tempfile.TemporaryDirectory() as temp_dir:
        config["vector_store"]["faiss"]["index_path"] = os.path.join(temp_dir, "versioning_index")

        from unittest.mock import patch, MagicMock

        with patch('embeddings.embedder.LANGCHAIN_AVAILABLE', True), \
             patch('embeddings.embedder.OpenAIEmbeddings') as mock_openai:

            mock_instance = MagicMock()
            mock_instance.embed_query.side_effect = lambda text: [0.1] * 1536
            mock_openai.return_value = mock_instance

            embedder = Embedder(config)
            vector_store = VectorStore(config)
            vector_store.initialize()

            # Same chunk, different versions
            chunk_id = "chunk-001"
            versions = ["v1", "v2", "v3"]

            for version in versions:
                embedding_obj = create_embedding(
                    chunk_id=chunk_id,
                    embedding_vector=embedder.embed(f"Content version {version}"),
                    model=embedder.model,
                    version=version
                )
                vector_store.insert([embedding_obj])
                print(f"✓ Stored version {version} for {chunk_id}")

            # Check available versions
            available_versions = vector_store.list_versions(chunk_id)
            print(f"✓ Available versions: {available_versions}")

            # Search in specific version
            query_embedding = embedder.embed("Content version v2")
            results_v2 = vector_store.search(query_embedding, top_k=5, version="v2")

            print("
✓ Search results (version v2 only):"            for result in results_v2:
                print(f"  {result['chunk_id']}:{result['version']} (score: {result['score']:.4f})")


if __name__ == "__main__":
    print("AI-Ready Data Platform - Embeddings Examples")
    print("=" * 50)

    # Uncomment to run examples
    example_embedding_generation()
    example_vector_storage()
    example_versioning()

