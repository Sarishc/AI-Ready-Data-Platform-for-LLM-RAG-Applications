"""
RAG Demo CLI

Interactive command-line demo of the Retrieval-Augmented Generation system.

This script demonstrates the complete AI data platform pipeline:
1. User enters a query
2. Query is converted to embedding
3. Similarity search finds relevant chunks
4. Context is assembled from retrieved chunks
5. Formatted prompt is displayed (simulating LLM input)

Features:
- Interactive query interface
- Source attribution and verification
- Performance metrics display
- Health checks and system status
- Sample queries for demonstration

Usage:
    python rag_demo.py                    # Interactive mode
    python rag_demo.py --query "your question"  # Single query
    python rag_demo.py --health            # System health check
    python rag_demo.py --stats             # System statistics
"""

import os
import sys
import yaml
import argparse
from typing import Dict, Any, Optional
from datetime import datetime

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from retrieval import RAGQueryProcessor
    from ingestion import setup_logging
    PLATFORM_AVAILABLE = True
except ImportError as e:
    print(f"❌ Platform modules not available: {e}")
    print("Please run the data pipeline first to generate embeddings.")
    PLATFORM_AVAILABLE = False


def load_config() -> Dict[str, Any]:
    """Load configuration for the demo."""
    config_path = os.path.join(os.path.dirname(__file__), 'config', 'config.yaml')
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        print(f"❌ Config file not found: {config_path}")
        print("Please ensure the data pipeline has been run to set up the system.")
        sys.exit(1)

    # Override retrieval settings for demo
    config.setdefault('retrieval', {})
    config['retrieval']['default_top_k'] = 3  # Show fewer results for demo
    config['retrieval']['max_top_k'] = 10

    return config


def format_result(result: Dict[str, Any]) -> str:
    """Format query result for display."""
    output = []
    output.append("=" * 80)
    output.append(f"🔍 QUERY: {result['query']}")
    output.append("=" * 80)

    output.append(f"\n📊 RESULTS ({result['total_results']} found in {result['execution_time']:.2f}s)")

    if result['total_results'] == 0:
        output.append("\n❌ No relevant results found.")
        return "\n".join(output)

    # Show results
    for i, res in enumerate(result['results'], 1):
        output.append(f"\n[{i}] SCORE: {res['score']:.4f}")
        output.append(f"    Document: {res['document_metadata'].get('title', res['doc_id'])}")
        output.append(f"    Source: {res['document_metadata'].get('source', 'unknown')}")
        output.append(f"    Chunk: {res['chunk_index']} (tokens: {res['chunk_metadata']['token_count']})")
        output.append(f"    Content: {res['chunk_text'][:150]}{'...' if len(res['chunk_text']) > 150 else ''}")

    # Show sources summary
    output.append(f"\n📚 SOURCES ({len(result['sources'])} total)")
    for i, source in enumerate(result['sources'], 1):
        output.append(f"  [{i}] {source['title']} ({source['source']}) - Score: {source['score']:.4f}")

    # Show context for LLM
    output.append(f"\n🤖 CONTEXT FOR LLM ({len(result['context'])} chars)")
    output.append("-" * 40)

    # Show a preview of the context (first 500 chars)
    context_preview = result['context'][:500]
    if len(result['context']) > 500:
        context_preview += "..."
    output.append(context_preview)

    output.append("-" * 40)

    return "\n".join(output)


def run_query_demo(processor: RAGQueryProcessor, query: str, top_k: Optional[int] = None) -> None:
    """Run a single query demo."""
    print(f"\n🔍 Processing query: '{query}'")

    try:
        # Run the query
        result = processor.query(query, top_k=top_k)

        # Display formatted results
        print(format_result(result))

        # Show RAG prompt
        print(f"\n💬 RAG PROMPT PREVIEW")
        print("=" * 40)
        rag_prompt = processor.generate_rag_prompt(query, result['context'])
        prompt_preview = rag_prompt[:300] + "..." if len(rag_prompt) > 300 else rag_prompt
        print(prompt_preview)
        print("=" * 40)

    except Exception as e:
        print(f"❌ Query failed: {e}")
        import traceback
        traceback.print_exc()


def interactive_demo(processor: RAGQueryProcessor) -> None:
    """Run interactive query demo."""
    print("🤖 AI Data Platform - RAG Demo")
    print("=" * 50)
    print("Ask questions about your documents!")
    print("Type 'quit' or 'exit' to end, 'help' for commands.")
    print()

    # Sample queries
    sample_queries = [
        "What is artificial intelligence?",
        "Tell me about machine learning algorithms",
        "How do vector databases work?",
        "What are the benefits of RAG systems?",
        "Explain the data processing pipeline"
    ]

    print("💡 Sample queries you can try:")
    for i, query in enumerate(sample_queries, 1):
        print(f"  {i}. {query}")
    print()

    while True:
        try:
            query = input("❓ Your question: ").strip()

            if not query:
                continue

            if query.lower() in ['quit', 'exit', 'q']:
                print("👋 Goodbye!")
                break

            if query.lower() == 'help':
                print("\n📖 Commands:")
                print("  'quit' - Exit the demo")
                print("  'stats' - Show system statistics")
                print("  'health' - Check system health")
                print("  'samples' - Show sample queries")
                print("  Or just type your question!")
                print()
                continue

            if query.lower() == 'stats':
                stats = processor.get_stats()
                print("\n📊 System Statistics:")
                print(f"  Documents: {stats['metadata_store'].get('documents_count', 0)}")
                print(f"  Chunks: {stats['metadata_store'].get('chunks_count', 0)}")
                print(f"  Embeddings: {stats['vector_store'].get('total_embeddings', 0)}")
                print(f"  Default top-k: {stats['retrieval_config']['default_top_k']}")
                print()
                continue

            if query.lower() == 'health':
                health = processor.validate_system_health()
                print(f"\n🏥 System Health: {health['overall_status'].upper()}")
                for check, status in health['checks'].items():
                    print(f"  {check}: {'✅' if status == 'healthy' else '❌'} {status}")
                if health['issues']:
                    print("  Issues:")
                    for issue in health['issues']:
                        print(f"    - {issue}")
                print()
                continue

            if query.lower() == 'samples':
                print("\n💡 Sample queries:")
                for i, sample in enumerate(sample_queries, 1):
                    print(f"  {i}. {sample}")
                print()
                continue

            # Check if it's a number (sample query selection)
            try:
                query_num = int(query)
                if 1 <= query_num <= len(sample_queries):
                    query = sample_queries[query_num - 1]
                    print(f"💡 Using sample query: {query}")
                else:
                    print(f"❌ Invalid sample number. Use 1-{len(sample_queries)}")
                    continue
            except ValueError:
                pass  # Not a number, treat as regular query

            # Run the query
            run_query_demo(processor, query)

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()


def main():
    if not PLATFORM_AVAILABLE:
        sys.exit(1)

    parser = argparse.ArgumentParser(description='RAG Demo CLI')
    parser.add_argument('--query', '-q', help='Single query to process')
    parser.add_argument('--top-k', '-k', type=int, help='Number of results to return')
    parser.add_argument('--health', action='store_true', help='Check system health')
    parser.add_argument('--stats', action='store_true', help='Show system statistics')
    parser.add_argument('--config', help='Path to config file')

    args = parser.parse_args()

    # Load configuration
    config = load_config()
    if args.config:
        with open(args.config, 'r') as f:
            config = yaml.safe_load(f)

    # Setup logging
    setup_logging(config)

    try:
        # Initialize RAG processor
        print("🚀 Initializing RAG Query Processor...")
        processor = RAGQueryProcessor(config)
        print("✅ RAG system ready!")

        # Run requested command
        if args.health:
            health = processor.validate_system_health()
            print(f"\n🏥 System Health: {health['overall_status'].upper()}")
            for check, status in health['checks'].items():
                print(f"  {check}: {'✅' if status == 'healthy' else '❌'} {status}")
            if health['issues']:
                for issue in health['issues']:
                    print(f"  ❌ {issue}")

        elif args.stats:
            stats = processor.get_stats()
            print("\n📊 System Statistics:")
            print(f"  Documents: {stats['metadata_store'].get('documents_count', 0)}")
            print(f"  Chunks: {stats['metadata_store'].get('chunks_count', 0)}")
            print(f"  Embeddings: {stats['vector_store'].get('total_embeddings', 0)}")
            print(f"  Embedding model: {stats['vector_store'].get('models', ['none'])[0]}")
            print(f"  Vector dimensions: {stats['vector_store'].get('dimension', 0)}")

        elif args.query:
            run_query_demo(processor, args.query, args.top_k)

        else:
            # Interactive mode
            interactive_demo(processor)

    except Exception as e:
        print(f"❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
