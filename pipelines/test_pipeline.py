"""
Test Runner for AI Data Pipeline

This script allows testing the pipeline logic without requiring a full Airflow setup.
Useful for development, debugging, and CI/CD pipelines.

Usage:
    python test_pipeline.py                    # Run full pipeline
    python test_pipeline.py --phase ingest    # Run only ingestion phase
    python test_pipeline.py --config custom_config.yaml
"""

import os
import sys
import yaml
import argparse
from datetime import datetime
from typing import Dict, Any, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from ingestion import PDFLoader, EmailLoader, setup_logging
    from processing import TextCleaner, DocumentChunker
    from embeddings import Embedder, VectorStore
    from metadata import MetadataStore
    from pipelines.airflow_dag import (
        initialize_pipeline, ingest_sources, clean_documents,
        chunk_documents, generate_embeddings, store_vectors,
        update_lineage, calculate_success_rate
    )
    PIPELINE_AVAILABLE = True
except ImportError as e:
    print(f"Error importing pipeline modules: {e}")
    PIPELINE_AVAILABLE = False


def load_test_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load test configuration."""
    if config_path and os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    else:
        # Use default config
        config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml')
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)

    # Override paths for testing
    test_data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
    config['paths'] = config.get('paths', {})
    config['paths']['data_directory'] = test_data_dir
    config['metadata'] = config.get('metadata', {})
    config['metadata']['lineage'] = config['metadata'].get('lineage', {})
    config['metadata']['lineage']['database_path'] = os.path.join(test_data_dir, 'test_lineage.db')

    # Override vector store path
    config['vector_store'] = config.get('vector_store', {})
    config['vector_store']['faiss'] = config['vector_store'].get('faiss', {})
    config['vector_store']['faiss']['index_path'] = os.path.join(test_data_dir, 'test_faiss_index')

    return config


def run_pipeline_phase(phase: str, pipeline_context: Dict[str, Any]) -> Dict[str, Any]:
    """Run a specific pipeline phase."""
    print(f"\n{'='*60}")
    print(f"Running Phase: {phase.upper()}")
    print('='*60)

    phase_functions = {
        'ingest': ingest_sources,
        'clean': clean_documents,
        'chunk': chunk_documents,
        'embed': generate_embeddings,
        'store': store_vectors,
        'lineage': update_lineage,
    }

    if phase not in phase_functions:
        raise ValueError(f"Unknown phase: {phase}")

    try:
        result = phase_functions[phase](pipeline_context)
        print(f"✓ Phase {phase} completed successfully")
        return result
    except Exception as e:
        print(f"✗ Phase {phase} failed: {e}")
        raise


def run_full_pipeline(config: Dict[str, Any], phases: Optional[list] = None) -> bool:
    """Run the complete pipeline or selected phases."""
    print("🚀 AI Data Platform Pipeline Test Runner")
    print("="*60)

    if not PIPELINE_AVAILABLE:
        print("❌ Pipeline modules not available. Please install dependencies.")
        return False

    # Default phases
    if phases is None:
        phases = ['init', 'ingest', 'clean', 'chunk', 'embed', 'store', 'lineage']

    try:
        pipeline_context = None

        for phase in phases:
            if phase == 'init':
                batch_id = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                pipeline_context = initialize_pipeline(config, batch_id)
                print(f"✓ Pipeline initialized with batch ID: {batch_id}")
            else:
                if pipeline_context is None:
                    raise ValueError("Pipeline not initialized")
                pipeline_context = run_pipeline_phase(phase, pipeline_context)

        # Final summary
        print(f"\n{'='*60}")
        print("🎯 PIPELINE EXECUTION COMPLETE")
        print('='*60)

        stats = pipeline_context.get('stats', {})
        success_rate = calculate_success_rate(stats)

        print(f"📊 Final Statistics:")
        print(f"  Documents processed: {stats.get('documents_processed', 0)}")
        print(f"  Chunks created: {stats.get('chunks_created', 0)}")
        print(f"  Embeddings generated: {stats.get('embeddings_generated', 0)}")
        print(f"  Success rate: {success_rate:.1f}%")
        print(f"  Errors: {len(stats.get('errors', []))}")

        if stats.get('errors'):
            print(f"\n❌ Errors encountered:")
            for error in stats['errors'][:5]:
                print(f"  - {error}")

        return success_rate >= 80.0  # Consider successful if >80% success rate

    except Exception as e:
        print(f"❌ Pipeline execution failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def create_sample_data():
    """Create sample data for testing."""
    print("Creating sample data for testing...")

    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
    pdf_dir = os.path.join(data_dir, 'pdfs')
    email_dir = os.path.join(data_dir, 'emails')

    # Create directories
    os.makedirs(pdf_dir, exist_ok=True)
    os.makedirs(email_dir, exist_ok=True)

    # Create sample email data (already exists from Phase 1)
    email_file = os.path.join(email_dir, 'sample_emails.json')
    if not os.path.exists(email_file):
        sample_emails = {
            "emails": [
                {
                    "subject": "Test Document 1",
                    "from": "test@example.com",
                    "to": "recipient@example.com",
                    "date": "2024-01-15T10:30:00Z",
                    "body": "This is a test email document with some content for pipeline testing."
                },
                {
                    "subject": "Test Document 2",
                    "from": "sender@example.com",
                    "to": "recipient@example.com",
                    "date": "2024-01-15T11:00:00Z",
                    "body": "Another test email with different content to validate the pipeline processing."
                }
            ]
        }

        with open(email_file, 'w') as f:
            json.dump(sample_emails, f, indent=2)

        print(f"✓ Created sample email data: {email_file}")

    print("✓ Sample data setup complete")


def main():
    parser = argparse.ArgumentParser(description='AI Data Pipeline Test Runner')
    parser.add_argument('--config', help='Path to configuration file')
    parser.add_argument('--phase', help='Run specific phase (ingest, clean, chunk, embed, store, lineage)')
    parser.add_argument('--create-sample-data', action='store_true', help='Create sample data for testing')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    args = parser.parse_args()

    if args.create_sample_data:
        create_sample_data()
        return

    if args.verbose:
        import logging
        logging.basicConfig(level=logging.DEBUG)

    config = load_test_config(args.config)

    if args.phase:
        # Run specific phase
        batch_id = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        pipeline_context = initialize_pipeline(config, batch_id)
        result_context = run_pipeline_phase(args.phase, pipeline_context)

        stats = result_context.get('stats', {})
        success_rate = calculate_success_rate(stats)
        print(f"\nPhase {args.phase} success rate: {success_rate:.1f}%")

    else:
        # Run full pipeline
        success = run_full_pipeline(config)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
