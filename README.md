# AI-Ready Data Platform for LLM RAG Applications

A production-grade data platform designed for building and managing AI-ready datasets for Retrieval-Augmented Generation (RAG) applications.

## 🏗️ Architecture Overview

This platform follows a modular, config-driven architecture that separates concerns across distinct stages of the data pipeline:

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────────┐
│  Ingestion  │ --> │  Processing  │ --> │ Embeddings  │ --> │  Retrieval   │
│   (Load)    │     │ (Clean/Chunk) │     │  (Vectorize)│     │   (Query)    │
└─────────────┘     └──────────────┘     └─────────────┘     └──────────────┘
       │                    │                    │                    │
       └────────────────────┴────────────────────┴────────────────────┘
                              │
                       ┌──────┴──────┐
                       │  Metadata   │
                       │ (Schema/    │
                       │  Lineage)   │
                       └─────────────┘
```

## 📊 Data Flow

### 1. **Ingestion Stage**
   - **Purpose**: Extract raw data from various sources
   - **Input**: PDF files, emails, APIs, databases, etc.
   - **Output**: Standardized document objects with metadata
   - **Key Features**:
     - Multi-format support (PDF, email, text, etc.)
     - Batch processing capabilities
     - Metadata extraction
     - Streaming support for large datasets

### 2. **Processing Stage**
   - **Purpose**: Clean, normalize, and chunk documents
   - **Input**: Raw documents from ingestion
   - **Output**: Clean, chunked text ready for embedding
   - **Key Features**:
     - Text cleaning and normalization
     - Intelligent chunking (respects structure, handles overlap)
     - PII removal (optional)
     - Multiple chunking strategies

### 3. **Embeddings Stage**
   - **Purpose**: Convert text chunks into vector embeddings
   - **Input**: Cleaned, chunked text
   - **Output**: Vector embeddings stored in vector database
   - **Key Features**:
     - Multiple embedding model support (OpenAI, HuggingFace, local)
     - Batch processing for efficiency
     - Embedding caching
     - Configurable dimensions

### 4. **Metadata Stage**
   - **Purpose**: Track data lineage and enforce schemas
   - **Input**: Data objects at all stages
   - **Output**: Lineage records and validation results
   - **Key Features**:
     - Full data provenance tracking
     - Schema validation
     - Relationship mapping (documents → chunks → embeddings)
     - Audit trail for compliance

### 5. **Retrieval Stage**
   - **Purpose**: Process queries and retrieve relevant context
   - **Input**: User queries (natural language)
   - **Output**: Ranked, relevant chunks for LLM context
   - **Key Features**:
     - Semantic search
     - Hybrid search (semantic + keyword)
     - Reranking (optional)
     - Context formatting for LLMs

## 📁 Repository Structure

```
ai-ready-data-platform/
│
├── ingestion/              # Data ingestion from various sources
│   ├── __init__.py
│   ├── pdf_loader.py       # PDF document loader
│   └── email_loader.py     # Email message loader
│
├── processing/             # Text cleaning and chunking
│   ├── __init__.py
│   ├── cleaner.py          # Text cleaning and normalization
│   └── chunker.py          # Document chunking strategies
│
├── embeddings/             # Vector embedding generation
│   ├── __init__.py
│   ├── embedder.py         # Embedding model interface
│   └── vector_store.py     # Vector database operations
│
├── metadata/               # Schema and lineage management
│   ├── __init__.py
│   ├── schema.py           # Data schema definitions
│   └── lineage.py          # Data lineage tracking
│
├── pipelines/              # Orchestration workflows
│   ├── __init__.py
│   └── airflow_dag.py      # Airflow DAG definitions
│
├── retrieval/              # RAG query processing
│   ├── __init__.py
│   └── rag_query.py        # Query processing and retrieval
│
├── config/                 # Configuration files
│   └── config.yaml         # Main configuration file
│
└── README.md               # This file
```

## 🔧 Design Principles

### 1. **Modularity**
   - Each module has a single, well-defined responsibility
   - Modules communicate through standardized interfaces
   - Easy to extend with new loaders, processors, or stores

### 2. **Config-Driven**
   - All behavior controlled through `config/config.yaml`
   - No hardcoded values in implementation
   - Environment-specific configurations supported

### 3. **Separation of Concerns**
   - Ingestion: Source-specific extraction
   - Processing: Format-agnostic cleaning/chunking
   - Embeddings: Model-agnostic vectorization
   - Storage: Database-agnostic vector operations
   - Metadata: Cross-cutting concerns

### 4. **Production-Ready**
   - Error handling and retries
   - Logging and monitoring hooks
   - Scalable batch processing
   - Idempotent operations
   - Data lineage for traceability

### 5. **Extensibility**
   - Plugin-style architecture for new loaders
   - Multiple backend support (vector stores, embedding models)
   - Strategy pattern for chunking and retrieval

## 🔄 Pipeline Execution

### Manual Execution
```python
# Example workflow (conceptual)
from ingestion import PDFLoader
from processing import TextCleaner, DocumentChunker
from embeddings import Embedder, VectorStore
from metadata import LineageTracker

# 1. Ingest
loader = PDFLoader(config)
documents = loader.load_batch(pdf_files)

# 2. Process
cleaner = TextCleaner(config)
chunker = DocumentChunker(config)
chunks = []
for doc in documents:
    cleaned = cleaner.clean(doc['text'])
    doc_chunks = chunker.chunk(cleaned['text'], doc['metadata'])
    chunks.extend(doc_chunks)

# 3. Embed
embedder = Embedder(config)
embeddings = embedder.embed_batch([c['text'] for c in chunks])

# 4. Store
vector_store = VectorStore(config)
vector_store.insert(embeddings, [c['metadata'] for c in chunks])

# 5. Track Lineage
lineage = LineageTracker(config)
# Record all transformations...
```

### Orchestrated Execution (Airflow)
- Scheduled ingestion and processing
- Dependency management between stages
- Failure handling and retries
- Monitoring and alerting

## 🎯 Use Cases

1. **Document Q&A Systems**: Ingest documents, create searchable knowledge base
2. **Enterprise Search**: Index internal documents, emails, wikis
3. **Customer Support**: Build knowledge base from support tickets and documentation
4. **Research Platforms**: Process research papers and create semantic search
5. **Content Recommendations**: Build embeddings for content similarity

## 🚀 Getting Started

### Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure**: Edit `config/config.yaml` with your settings

3. **Test Ingestion**:
   ```bash
   python test_ingestion.py
   ```

### Usage Examples

#### PDF Ingestion
```python
from ingestion import PDFLoader, setup_logging
import yaml

# Load configuration
with open("config/config.yaml", 'r') as f:
    config = yaml.safe_load(f)

setup_logging(config)

# Initialize loader
pdf_loader = PDFLoader(config)

# Load a single PDF
document = pdf_loader.load("path/to/document.pdf")

# Load multiple PDFs
documents = pdf_loader.load_batch(["doc1.pdf", "doc2.pdf"])
```

#### Email Ingestion
```python
from ingestion import EmailLoader, setup_logging
import yaml

# Load configuration
with open("config/config.yaml", 'r') as f:
    config = yaml.safe_load(f)

setup_logging(config)

# Initialize loader
email_loader = EmailLoader(config)

# Load emails from JSON export
documents = email_loader.load_from_json("data/emails_export.json")
```

### Document Schema

All loaders return standardized documents with this schema:
```python
{
    "doc_id": "uuid",
    "source": "pdf | email",
    "author": "...",
    "created_at": "ISO timestamp",
    "raw_text": "...",
    "ingested_at": "ISO timestamp",
    "metadata": {...}
}
```

## ✅ Implementation Status

### Phase 0: Architecture & Repo Setup ✓
- [x] Repository structure
- [x] Configuration system
- [x] Documentation

### Phase 1: Unstructured Data Ingestion ✓
- [x] PDF loader with text and metadata extraction
- [x] Email loader for JSON exports
- [x] Unified document schema
- [x] Error handling and logging
- [x] Batch processing support

### Phase 2: Data Cleaning, Chunking & Normalization ✓
- [x] Text cleaning (headers, footers, signatures, whitespace)
- [x] Sentence-aware chunking
- [x] Token counting (tiktoken + approximation)
- [x] Chunk metadata enrichment
- [x] Configurable chunking strategies
- [x] Batch processing support

### Phase 3: Embedding Generation & Vector Storage ✓
- [x] Embedding generation using LangChain (OpenAI, HuggingFace, local)
- [x] FAISS-based vector store with metadata handling
- [x] Embedding versioning support
- [x] Metadata tracking (model, version, timestamps)
- [x] Similarity search with filtering
- [x] Upsert operations for embedding updates

### Phase 4: Metadata Store & Data Lineage ✓
- [x] SQLite-based metadata storage with referential integrity
- [x] Comprehensive schemas for documents, chunks, and embeddings
- [x] Lineage tracking through complete data pipeline
- [x] Trace embeddings back to source documents
- [x] Audit trail for compliance and debugging

### Phase 5: Airflow Orchestration ✓
- [x] End-to-end Airflow DAG with 7 pipeline stages
- [x] Idempotent task design with proper state management
- [x] Task-level retries and comprehensive error handling
- [x] Config-driven execution with environment variable support
- [x] Pipeline monitoring, logging, and success rate calculation
- [x] Production-ready with enterprise-grade reliability

### Phase 6: RAG Retrieval Demo ✓
- [x] Complete RAG query processing pipeline
- [x] Semantic similarity search over vector store
- [x] Context assembly from top-k retrieved chunks
- [x] LLM prompt generation with source attribution
- [x] Interactive CLI demo interface
- [x] Query result validation and source verification
- [x] Business impact demonstration with sample queries
- [x] Transformation history and error tracking

### Phase 3: Embeddings (Planned)
- [ ] Embedding generation
- [ ] Vector store integration

### Phase 4: Retrieval (Planned)
- [ ] RAG query processing
- [ ] Semantic search

## 📝 Next Steps

- [ ] Implement processing modules (cleaning, chunking)
- [ ] Integrate embedding models
- [ ] Set up vector database
- [ ] Build Airflow DAGs
- [ ] Add comprehensive tests
- [ ] Add monitoring and logging
- [ ] Create deployment guides

## 🔐 Security Considerations

- Store API keys in environment variables, not config files
- Implement PII detection and removal for sensitive data
- Use secure connections for database and API access
- Audit data access through lineage tracking
- Implement access controls for vector store operations

## 📚 Technology Stack

- **Language**: Python 3.8+
- **Orchestration**: Apache Airflow
- **Vector Stores**: Chroma, Pinecone, Weaviate, Qdrant, FAISS
- **Embeddings**: OpenAI, HuggingFace, Sentence Transformers
- **Configuration**: YAML
- **Schema Validation**: Pydantic/JSON Schema
- **Lineage Storage**: SQLite/PostgreSQL

---

**Note**: This is a structural foundation. Implementation details will be added in subsequent phases.

