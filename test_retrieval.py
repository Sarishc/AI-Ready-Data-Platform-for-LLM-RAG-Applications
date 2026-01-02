"""
Test script for retrieval module.

This script tests the RAG query processing functionality.
"""

import json
import yaml
import tempfile
import os
from retrieval import RAGQueryProcessor
from ingestion import setup_logging


def test_rag_processor():
    """Test RAG query processor functionality."""
    print("\n" + "="*60)
    print("Testing RAG Query Processor")
    print("="*60)

    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)

    setup_logging(config)

    try:
        # Initialize processor
        processor = RAGQueryProcessor(config)
        print("✓ RAGQueryProcessor initialized")

        # Test system health
        health = processor.validate_system_health()
        print(f"✓ System health check: {health['overall_status']}")

        if health['overall_status'] != 'healthy':
            print("⚠️  System not fully ready for testing:")
            for issue in health['issues']:
                print(f"  - {issue}")
            return False

        # Test basic query (may not find results if no data)
        test_query = "test query for system validation"
        print(f"\n🔍 Testing basic query: '{test_query}'")

        result = processor.query(test_query, top_k=3)
        print("✓ Query executed successfully")
        print(f"  Results found: {result['total_results']}")
        print(f"  Execution time: {result['execution_time']:.2f}s")

        # Test context formatting
        context = processor.format_context(result.get('results', []))
        print(f"✓ Context formatted ({len(context)} chars)")

        # Test RAG prompt generation
        if result['total_results'] > 0:
            prompt = processor.generate_rag_prompt(test_query, context)
            print(f"✓ RAG prompt generated ({len(prompt)} chars)")

            # Show prompt preview
            preview = prompt[:200] + "..." if len(prompt) > 200 else prompt
            print(f"  Prompt preview: {preview}")

        # Test statistics
        stats = processor.get_stats()
        print("\n✓ System statistics retrieved:")
        print(f"  Vector store: {stats['vector_store'].get('total_embeddings', 0)} embeddings")
        print(f"  Metadata store: {stats['metadata_store'].get('documents_count', 0)} documents")

        return True

    except Exception as e:
        print(f"✗ RAG processor test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_query_processing():
    """Test query processing components."""
    print("\n" + "="*60)
    print("Testing Query Processing Components")
    print("="*60)

    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)

    setup_logging(config)

    try:
        processor = RAGQueryProcessor(config)

        # Test different query types
        test_queries = [
            "What is artificial intelligence?",
            "How do machine learning algorithms work?",
            "This is a test query that should not match anything"
        ]

        for query in test_queries:
            print(f"\n🔍 Testing query: '{query}'")

            result = processor.query(query, top_k=2)

            print(f"  ✓ Found {result['total_results']} results")
            print(f"  ✓ Execution time: {result['execution_time']:.2f}s")

            # Show top result if available
            if result['results']:
                top_result = result['results'][0]
                print(f"  ✓ Top result score: {top_result['score']:.4f}")
                print(f"  ✓ Source document: {top_result['doc_id']}")

        # Test hybrid search if enabled
        if processor.hybrid_search_enabled:
            print(f"\n🔍 Testing hybrid search...")
            hybrid_result = processor.hybrid_search("artificial intelligence", top_k=2)
            print(f"  ✓ Hybrid search found {hybrid_result.get('total_results', 0)} results")
        else:
            print("\nℹ️  Hybrid search disabled (reranking.hybrid_search.enabled = false)")
        return True

    except Exception as e:
        print(f"✗ Query processing test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_context_formatting():
    """Test context formatting and source attribution."""
    print("\n" + "="*60)
    print("Testing Context Formatting")
    print("="*60)

    # Create mock results for testing
    mock_results = [
        {
            "chunk_id": "chunk-001",
            "doc_id": "doc-001",
            "score": 0.95,
            "chunk_text": "This is a sample chunk of text content.",
            "chunk_index": 0,
            "chunk_metadata": {"token_count": 8, "char_count": 41},
            "document_metadata": {
                "source": "pdf",
                "title": "Sample Document",
                "author": "Test Author"
            }
        },
        {
            "chunk_id": "chunk-002",
            "doc_id": "doc-002",
            "score": 0.87,
            "chunk_text": "Another piece of content from a different document.",
            "chunk_index": 1,
            "chunk_metadata": {"token_count": 9, "char_count": 52},
            "document_metadata": {
                "source": "email",
                "title": "Email Subject",
                "author": "Another Author"
            }
        }
    ]

    # Load config and create processor
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)

    setup_logging(config)

    try:
        processor = RAGQueryProcessor(config)

        # Test context formatting
        context = processor.format_context(mock_results)
        print("✓ Context formatted successfully")
        print(f"  Length: {len(context)} characters")

        # Check for expected elements
        if "[1]" in context and "[2]" in context:
            print("✓ Source numbering included")
        else:
            print("✗ Source numbering missing")
            return False

        if "Sample Document" in context and "Email Subject" in context:
            print("✓ Document titles included")
        else:
            print("✗ Document titles missing")
            return False

        # Test RAG prompt generation
        test_query = "What is this about?"
        prompt = processor.generate_rag_prompt(test_query, context)
        print("✓ RAG prompt generated successfully")
        print(f"  Prompt length: {len(prompt)} characters")

        if test_query in prompt and "Instructions:" in prompt:
            print("✓ Prompt structure correct")
        else:
            print("✗ Prompt structure incorrect")
            return False

        # Test source extraction
        sources = processor._extract_sources(mock_results)
        print(f"✓ Sources extracted: {len(sources)} sources")
        print(f"  Source 1: {sources[0]['title']} ({sources[0]['source']})")

        return True

    except Exception as e:
        print(f"✗ Context formatting test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AI-Ready Data Platform - Retrieval Module Tests")
    print("="*60)

    results = []

    # Test RAG processor
    results.append(("RAG Processor", test_rag_processor()))

    # Test query processing
    results.append(("Query Processing", test_query_processing()))

    # Test context formatting
    results.append(("Context Formatting", test_context_formatting()))

    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name}: {status}")

    all_passed = all(result[1] for result in results)
    print(f"\nOverall: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")
    print("\n💡 Note: If system health checks fail, run the data pipeline first:")
    print("   python pipelines/test_pipeline.py")
