"""
Airflow DAG for AI Data Pipeline Orchestration

Production-ready DAG that orchestrates the complete AI-ready data platform pipeline:
ingestion → cleaning → chunking → embedding → storage → lineage tracking

Design Decisions:
- Idempotent tasks: Can be rerun safely without duplicating data
- Config-driven: All behavior controlled by YAML configuration
- Task isolation: Each task handles one responsibility
- Error handling: Comprehensive error handling with retries
- Monitoring: Detailed logging and metrics collection
- Scalability: Designed for batch processing of multiple documents

Pipeline Flow:
    ingest_sources → clean_documents → chunk_documents →
    generate_embeddings → store_vectors → update_lineage → validate_pipeline

Author: AI Data Platform Team
"""

import os
import json
import yaml
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any, Optional, Tuple

# Airflow imports
from airflow import DAG
from airflow.decorators import dag, task
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.dummy import DummyOperator
from airflow.utils.trigger_rule import TriggerRule
from airflow.models import Variable
from airflow.utils.state import DagRunState

# Pipeline module imports
try:
    from ingestion import PDFLoader, EmailLoader, setup_logging
    from processing import TextCleaner, DocumentChunker, get_token_counter
    from embeddings import Embedder, VectorStore
    from metadata import MetadataStore
    PIPELINE_MODULES_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Pipeline modules not available: {e}")
    PIPELINE_MODULES_AVAILABLE = False


# Default DAG configuration
default_args = {
    'owner': 'ai-data-platform',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1, tzinfo=timezone.utc),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
    'retry_exponential_backoff': True,
    'max_retry_delay': timedelta(hours=1),
    'execution_timeout': timedelta(hours=4),
    'catchup': False,
    'tags': ['ai', 'data-platform', 'embeddings', 'rag']
}


def load_pipeline_config() -> Dict[str, Any]:
    """
    Load pipeline configuration from Airflow variables or file.

    Design Decision: Config-driven execution allows environment-specific
    tuning without code changes. Falls back to local config file.
    """
    try:
        # Try Airflow variable first (production)
        config_yaml = Variable.get("ai_data_pipeline_config")
        config = yaml.safe_load(config_yaml)
    except:
        # Fallback to local config file (development)
        config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml')
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)

    return config


def get_batch_id() -> str:
    """
    Generate unique batch identifier for this pipeline run.

    Design Decision: Batch IDs enable tracking and debugging of
    specific pipeline executions across all components.
    """
    return f"batch_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"


def initialize_pipeline(config: Dict[str, Any], batch_id: str) -> Dict[str, Any]:
    """
    Initialize pipeline components and return context.

    Design Decision: Centralized initialization ensures all components
    use consistent configuration and logging setup.
    """
    if not PIPELINE_MODULES_AVAILABLE:
        raise ImportError("Pipeline modules not available. Install required dependencies.")

    # Setup logging with batch context
    setup_logging(config)

    # Initialize components
    metadata_store = MetadataStore(config)
    pdf_loader = PDFLoader(config)
    email_loader = EmailLoader(config)
    text_cleaner = TextCleaner(config)
    chunker = DocumentChunker(config)
    embedder = Embedder(config)
    vector_store = VectorStore(config)
    vector_store.initialize()

    return {
        'batch_id': batch_id,
        'config': config,
        'metadata_store': metadata_store,
        'pdf_loader': pdf_loader,
        'email_loader': email_loader,
        'text_cleaner': text_cleaner,
        'chunker': chunker,
        'embedder': embedder,
        'vector_store': vector_store,
        'stats': {
            'documents_processed': 0,
            'chunks_created': 0,
            'embeddings_generated': 0,
            'errors': []
        }
    }


@task(task_id='initialize_pipeline', retries=1)
def initialize_pipeline_task(**context) -> Dict[str, Any]:
    """
    Initialize pipeline components and context.

    Task Design: Lightweight initialization that validates
    configuration and sets up all required components.
    """
    batch_id = get_batch_id()
    config = load_pipeline_config()

    print(f"Initializing AI Data Pipeline - Batch: {batch_id}")

    try:
        pipeline_context = initialize_pipeline(config, batch_id)

        # Log initialization
        print(f"✓ Pipeline initialized successfully")
        print(f"  Batch ID: {batch_id}")
        print(f"  Embedding model: {pipeline_context['embedder'].model}")
        print(f"  Vector store: {pipeline_context['vector_store'].collection_name}")

        return pipeline_context

    except Exception as e:
        print(f"✗ Pipeline initialization failed: {e}")
        raise


@task(task_id='ingest_sources', retries=2, retry_delay=timedelta(minutes=2))
def ingest_sources(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Ingest documents from configured sources (PDFs, emails).

    Task Design: Idempotent ingestion that checks for existing documents
    and only processes new ones. Supports multiple source types.

    Design Decision: Batch processing with error isolation - individual
    document failures don't stop the entire batch.
    """
    print(f"\n{'='*60}")
    print("PHASE 1: Data Ingestion")
    print('='*60)

    config = pipeline_context['config']
    metadata_store = pipeline_context['metadata_store']
    pdf_loader = pipeline_context['pdf_loader']
    email_loader = pipeline_context['email_loader']

    documents = []
    errors = []

    # Ingest PDFs
    pdf_config = config.get('ingestion', {}).get('pdf', {})
    if pdf_config.get('enabled', True):
        print("\n📄 Ingesting PDF documents...")

        # Get PDF files to process (configurable source)
        pdf_files = get_pdf_files_to_process(config)

        if pdf_files:
            pdf_docs = pdf_loader.load_batch(pdf_files)
            print(f"✓ Loaded {len(pdf_docs)} PDF documents")

            # Store in metadata (idempotent)
            for doc in pdf_docs:
                try:
                    success, error = metadata_store.store_document(doc)
                    if success:
                        documents.append(doc)
                        print(f"  ✓ Stored: {doc['doc_id']}")
                    else:
                        errors.append(f"PDF storage failed for {doc.get('doc_id', 'unknown')}: {error}")
                        print(f"  ✗ Failed: {error}")
                except Exception as e:
                    errors.append(f"PDF processing error for {doc.get('doc_id', 'unknown')}: {str(e)}")
                    print(f"  ✗ Error: {str(e)}")
        else:
            print("ℹ️  No PDF files to process")

    # Ingest emails
    email_config = config.get('ingestion', {}).get('email', {})
    if email_config.get('enabled', False):
        print("\n📧 Ingesting email documents...")

        # Get email sources to process
        email_sources = get_email_sources_to_process(config)

        for source in email_sources:
            try:
                if source.endswith('.json'):
                    email_docs = email_loader.load_from_json(source)
                else:
                    # Could extend to support other email formats
                    continue

                print(f"✓ Loaded {len(email_docs)} emails from {source}")

                # Store in metadata (idempotent)
                for doc in email_docs:
                    try:
                        success, error = metadata_store.store_document(doc)
                        if success:
                            documents.append(doc)
                            print(f"  ✓ Stored: {doc['doc_id']}")
                        else:
                            errors.append(f"Email storage failed for {doc.get('doc_id', 'unknown')}: {error}")
                    except Exception as e:
                        errors.append(f"Email processing error for {doc.get('doc_id', 'unknown')}: {str(e)}")

            except Exception as e:
                errors.append(f"Email source processing failed for {source}: {str(e)}")
                print(f"✗ Email source error: {str(e)}")

    # Update pipeline context
    pipeline_context['documents'] = documents
    pipeline_context['stats']['documents_processed'] = len(documents)
    pipeline_context['stats']['errors'].extend(errors)

    print(f"\n📊 Ingestion Summary:")
    print(f"  Documents processed: {len(documents)}")
    print(f"  Errors: {len(errors)}")

    if errors:
        print("  Error details:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"    - {error}")

    return pipeline_context


@task(task_id='clean_documents', retries=2)
def clean_documents(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Clean and normalize document text.

    Task Design: Processes documents in parallel batches,
    updates metadata with cleaning results.
    """
    print(f"\n{'='*60}")
    print("PHASE 2: Text Cleaning & Normalization")
    print('='*60)

    documents = pipeline_context.get('documents', [])
    if not documents:
        print("ℹ️  No documents to clean")
        return pipeline_context

    text_cleaner = pipeline_context['text_cleaner']
    metadata_store = pipeline_context['metadata_store']

    cleaned_documents = []
    errors = []

    print(f"\n🧹 Cleaning {len(documents)} documents...")

    for doc in documents:
        try:
            doc_id = doc['doc_id']
            raw_text = doc['raw_text']

            # Clean text
            cleaning_result = text_cleaner.clean(raw_text, doc.get('metadata', {}))

            # Update document with cleaned text
            cleaned_doc = doc.copy()
            cleaned_doc['cleaned_text'] = cleaning_result['cleaned_text']
            cleaned_doc['cleaning_metadata'] = cleaning_result['cleaning_metadata']

            # Store cleaning metadata
            metadata_store.store_document(cleaned_doc)  # Idempotent update

            cleaned_documents.append(cleaned_doc)

            reduction = cleaning_result['cleaning_metadata']['reduction_percent']
            print(f"✓ Cleaned: {doc_id} ({reduction:.1f}% reduction)")

        except Exception as e:
            errors.append(f"Cleaning failed for {doc.get('doc_id', 'unknown')}: {str(e)}")
            print(f"✗ Cleaning error: {str(e)}")

    pipeline_context['cleaned_documents'] = cleaned_documents
    pipeline_context['stats']['errors'].extend(errors)

    print(f"\n📊 Cleaning Summary:")
    print(f"  Documents cleaned: {len(cleaned_documents)}")
    print(f"  Errors: {len(errors)}")

    return pipeline_context


@task(task_id='chunk_documents', retries=2)
def chunk_documents(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Split documents into optimized chunks.

    Task Design: Batch processing with configurable chunking strategy,
    stores chunk metadata for lineage tracking.
    """
    print(f"\n{'='*60}")
    print("PHASE 3: Document Chunking")
    print('='*60)

    cleaned_documents = pipeline_context.get('cleaned_documents', [])
    if not cleaned_documents:
        print("ℹ️  No documents to chunk")
        return pipeline_context

    chunker = pipeline_context['chunker']
    metadata_store = pipeline_context['metadata_store']

    all_chunks = []
    errors = []

    print(f"\n✂️  Chunking {len(cleaned_documents)} documents...")

    for doc in cleaned_documents:
        try:
            doc_id = doc['doc_id']
            text = doc.get('cleaned_text', doc.get('raw_text', ''))

            if not text or not text.strip():
                print(f"⚠️  Skipping empty document: {doc_id}")
                continue

            # Generate chunks
            chunks = chunker.chunk(text, doc_id, doc.get('metadata', {}))

            if chunks:
                # Store chunk metadata
                transformations = {
                    'chunking_strategy': chunker.strategy,
                    'chunk_size': chunker.chunk_size,
                    'chunk_overlap': chunker.chunk_overlap,
                    'chunks_created': len(chunks)
                }

                success, error = metadata_store.store_chunks(doc_id, chunks, transformations)
                if success:
                    all_chunks.extend(chunks)
                    print(f"✓ Chunked: {doc_id} → {len(chunks)} chunks")
                else:
                    errors.append(f"Chunk storage failed for {doc_id}: {error}")
            else:
                print(f"⚠️  No chunks generated for: {doc_id}")

        except Exception as e:
            errors.append(f"Chunking failed for {doc.get('doc_id', 'unknown')}: {str(e)}")
            print(f"✗ Chunking error: {str(e)}")

    pipeline_context['chunks'] = all_chunks
    pipeline_context['stats']['chunks_created'] = len(all_chunks)
    pipeline_context['stats']['errors'].extend(errors)

    print(f"\n📊 Chunking Summary:")
    print(f"  Total chunks created: {len(all_chunks)}")
    print(f"  Average chunks per document: {len(all_chunks)/max(1, len(cleaned_documents)):.1f}")
    print(f"  Errors: {len(errors)}")

    return pipeline_context


@task(task_id='generate_embeddings', retries=3, retry_delay=timedelta(minutes=5))
def generate_embeddings(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Generate vector embeddings for document chunks.

    Task Design: Batch embedding generation with error handling,
    supports multiple models and versions. Most resource-intensive task.
    """
    print(f"\n{'='*60}")
    print("PHASE 4: Embedding Generation")
    print('='*60)

    chunks = pipeline_context.get('chunks', [])
    if not chunks:
        print("ℹ️  No chunks to embed")
        return pipeline_context

    embedder = pipeline_context['embedder']
    metadata_store = pipeline_context['metadata_store']

    embeddings = []
    errors = []

    print(f"\n🧠 Generating embeddings for {len(chunks)} chunks...")
    print(f"  Model: {embedder.model}")
    print(f"  Dimensions: {embedder.dimensions}")

    # Process in batches to manage memory and API limits
    batch_size = embedder.batch_size

    for i in range(0, len(chunks), batch_size):
        batch_chunks = chunks[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(chunks) + batch_size - 1) // batch_size

        print(f"  Processing batch {batch_num}/{total_batches} ({len(batch_chunks)} chunks)...")

        try:
            # Extract chunk IDs and texts
            chunk_ids = [chunk['chunk_id'] for chunk in batch_chunks]
            texts = [chunk['chunk_text'] for chunk in batch_chunks]

            # Generate embeddings
            batch_embeddings = embedder.create_embedding_objects(
                chunk_ids=chunk_ids,
                texts=texts,
                version="v1"  # Could be made configurable
            )

            # Store embeddings
            success, error = metadata_store.store_embeddings(batch_embeddings)
            if success:
                embeddings.extend(batch_embeddings)
                print(f"    ✓ Generated {len(batch_embeddings)} embeddings")
            else:
                errors.append(f"Embedding storage failed for batch {batch_num}: {error}")

        except Exception as e:
            errors.append(f"Embedding generation failed for batch {batch_num}: {str(e)}")
            print(f"    ✗ Batch error: {str(e)}")

    pipeline_context['embeddings'] = embeddings
    pipeline_context['stats']['embeddings_generated'] = len(embeddings)
    pipeline_context['stats']['errors'].extend(errors)

    print(f"\n📊 Embedding Summary:")
    print(f"  Embeddings generated: {len(embeddings)}")
    print(f"  Model: {embedder.model}")
    print(f"  Dimensions: {embedder.dimensions}")
    print(f"  Errors: {len(errors)}")

    return pipeline_context


@task(task_id='store_vectors', retries=2)
def store_vectors(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Store embeddings in vector database.

    Task Design: Updates FAISS indices and synchronizes
    metadata with vector storage.
    """
    print(f"\n{'='*60}")
    print("PHASE 5: Vector Storage")
    print('='*60)

    embeddings = pipeline_context.get('embeddings', [])
    if not embeddings:
        print("ℹ️  No embeddings to store")
        return pipeline_context

    vector_store = pipeline_context['vector_store']
    metadata_store = pipeline_context['metadata_store']

    errors = []

    print(f"\n💾 Storing {len(embeddings)} embeddings in vector database...")

    try:
        # Store embeddings in vector database
        success = vector_store.insert(embeddings)
        if success:
            print(f"✓ Stored {len(embeddings)} embeddings in FAISS")

            # Update FAISS index mappings in metadata
            embedding_to_index = {}
            for i, embedding in enumerate(embeddings):
                # FAISS assigns sequential indices, but we'll use embedding IDs for mapping
                embedding_to_index[embedding['embedding_id']] = i

            success, error = metadata_store.update_faiss_indices(embedding_to_index)
            if success:
                print("✓ Updated FAISS index mappings in metadata")
            else:
                errors.append(f"FAISS index update failed: {error}")
        else:
            errors.append("Vector store insertion failed")

    except Exception as e:
        errors.append(f"Vector storage failed: {str(e)}")
        print(f"✗ Storage error: {str(e)}")

    pipeline_context['stats']['errors'].extend(errors)

    print(f"\n📊 Storage Summary:")
    print(f"  Embeddings stored: {len(embeddings) if not errors else 0}")
    print(f"  Errors: {len(errors)}")

    return pipeline_context


@task(task_id='update_lineage', retries=1)
def update_lineage(pipeline_context: Dict[str, Any], **context) -> Dict[str, Any]:
    """
    Finalize lineage tracking and generate pipeline summary.

    Task Design: Lightweight task that validates pipeline completion
    and generates summary statistics.
    """
    print(f"\n{'='*60}")
    print("PHASE 6: Lineage & Summary")
    print('='*60)

    metadata_store = pipeline_context['metadata_store']
    batch_id = pipeline_context['batch_id']

    print(f"\n📋 Finalizing pipeline lineage for batch: {batch_id}")

    # Validate data quality
    print("\n🔍 Validating data quality...")
    quality_report = metadata_store.validate_data_quality()

    if quality_report['overall_status'] == 'healthy':
        print("✓ Data quality validation passed")
    else:
        print(f"⚠️  Data quality issues found: {len(quality_report.get('issues', []))}")

    # Generate pipeline summary
    stats = pipeline_context.get('stats', {})

    summary = {
        'batch_id': batch_id,
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'pipeline_version': '1.0',
        'execution_summary': {
            'documents_processed': stats.get('documents_processed', 0),
            'chunks_created': stats.get('chunks_created', 0),
            'embeddings_generated': stats.get('embeddings_generated', 0),
            'errors_count': len(stats.get('errors', [])),
            'success_rate': calculate_success_rate(stats)
        },
        'configuration': {
            'embedding_model': pipeline_context.get('embedder', {}).model,
            'chunking_strategy': pipeline_context.get('chunker', {}).strategy,
            'vector_store': pipeline_context.get('vector_store', {}).collection_name
        },
        'data_quality': quality_report
    }

    # Log summary
    print(f"\n📊 Pipeline Execution Summary:")
    print(f"  Batch ID: {batch_id}")
    print(f"  Documents: {summary['execution_summary']['documents_processed']}")
    print(f"  Chunks: {summary['execution_summary']['chunks_created']}")
    print(f"  Embeddings: {summary['execution_summary']['embeddings_generated']}")
    print(f"  Success Rate: {summary['execution_summary']['success_rate']:.1f}%")
    print(f"  Errors: {summary['execution_summary']['errors_count']}")

    if summary['execution_summary']['errors_count'] > 0:
        print(f"\n❌ Errors encountered:")
        for error in stats.get('errors', [])[:5]:  # Show first 5
            print(f"  - {error}")

    # Store summary in metadata (optional)
    pipeline_context['pipeline_summary'] = summary

    return pipeline_context


@task(task_id='validate_pipeline', trigger_rule=TriggerRule.ALL_SUCCESS)
def validate_pipeline(pipeline_context: Dict[str, Any], **context) -> str:
    """
    Final validation and success confirmation.

    Task Design: Only runs if all previous tasks succeeded.
    Provides final confirmation of pipeline completion.
    """
    print(f"\n{'='*60}")
    print("✅ PIPELINE VALIDATION COMPLETE")
    print('='*60)

    batch_id = pipeline_context.get('batch_id', 'unknown')
    stats = pipeline_context.get('stats', {})

    success_rate = calculate_success_rate(stats)

    if success_rate >= 95.0:  # Configurable threshold
        print(f"🎉 Pipeline completed successfully!")
        print(f"   Batch: {batch_id}")
        print(f"   Success Rate: {success_rate:.1f}%")
        print(f"   Ready for RAG applications")

        # Could trigger downstream DAGs here
        # trigger_next_dag()

        return "success"
    else:
        raise Exception(f"Pipeline validation failed: Success rate {success_rate:.1f}% below threshold")


def calculate_success_rate(stats: Dict[str, Any]) -> float:
    """Calculate pipeline success rate."""
    total_operations = (
        stats.get('documents_processed', 0) +
        stats.get('chunks_created', 0) +
        stats.get('embeddings_generated', 0)
    )

    if total_operations == 0:
        return 100.0

    errors = len(stats.get('errors', []))
    successful_operations = total_operations - errors

    return (successful_operations / total_operations) * 100.0


def get_pdf_files_to_process(config: Dict[str, Any]) -> List[str]:
    """
    Determine which PDF files to process.

    Design Decision: Configurable data sources allow different
    environments (dev, staging, prod) to process different data.
    """
    # In production, this could query a data catalog or file system
    # For now, return configured test files or empty list

    data_dir = config.get('paths', {}).get('data_directory', './data')
    pdf_dir = os.path.join(data_dir, 'pdfs')

    if os.path.exists(pdf_dir):
        return [os.path.join(pdf_dir, f) for f in os.listdir(pdf_dir)
                if f.lower().endswith('.pdf')]
    else:
        print(f"PDF directory not found: {pdf_dir}")
        return []


def get_email_sources_to_process(config: Dict[str, Any]) -> List[str]:
    """
    Determine which email sources to process.
    """
    data_dir = config.get('paths', {}).get('data_directory', './data')
    email_dir = os.path.join(data_dir, 'emails')

    if os.path.exists(email_dir):
        return [os.path.join(email_dir, f) for f in os.listdir(email_dir)
                if f.lower().endswith('.json')]
    else:
        print(f"Email directory not found: {email_dir}")
        return []


# DAG Definition
dag = DAG(
    'ai_data_pipeline',
    default_args=default_args,
    description='End-to-end AI-ready data platform pipeline: ingest → clean → chunk → embed → store → lineage',
    schedule_interval=timedelta(hours=6),  # Run every 6 hours
    catchup=False,
    max_active_runs=1,  # Prevent concurrent runs
    tags=['ai', 'data-platform', 'embeddings', 'rag', 'production'],
    doc_md="""
    # AI Data Platform Pipeline

    This DAG orchestrates the complete AI-ready data platform pipeline:

    ## Pipeline Stages
    1. **ingest_sources**: Load documents from PDFs and emails
    2. **clean_documents**: Clean and normalize text
    3. **chunk_documents**: Split documents into optimal chunks
    4. **generate_embeddings**: Generate vector embeddings
    5. **store_vectors**: Store embeddings in FAISS vector database
    6. **update_lineage**: Track complete data lineage
    7. **validate_pipeline**: Final validation and success confirmation

    ## Design Principles
    - **Idempotent**: Safe to rerun without duplicating data
    - **Config-driven**: All behavior controlled by configuration
    - **Error-resilient**: Individual failures don't stop batch processing
    - **Observable**: Comprehensive logging and monitoring
    - **Scalable**: Batch processing with configurable sizes

    ## Monitoring
    - Pipeline statistics logged at each stage
    - Data quality validation
    - Error tracking and reporting
    - Success rate calculation

    ## Configuration
    Configure via Airflow Variables (`ai_data_pipeline_config`) or local `config/config.yaml`.
    """
)

# Task definitions using TaskFlow API
pipeline_init = initialize_pipeline_task()

pipeline_ingest = ingest_sources(pipeline_init)

pipeline_clean = clean_documents(pipeline_ingest)

pipeline_chunk = chunk_documents(pipeline_clean)

pipeline_embed = generate_embeddings(pipeline_chunk)

pipeline_store = store_vectors(pipeline_embed)

pipeline_lineage = update_lineage(pipeline_store)

pipeline_validate = validate_pipeline(pipeline_lineage)

# Task dependencies (linear pipeline)
pipeline_init >> pipeline_ingest >> pipeline_clean >> pipeline_chunk >> pipeline_embed >> pipeline_store >> pipeline_lineage >> pipeline_validate

# Alternative: Parallel processing (if needed in future)
# pipeline_init >> [pipeline_ingest, pipeline_clean] >> pipeline_chunk >> pipeline_embed >> pipeline_store >> pipeline_lineage >> pipeline_validate

