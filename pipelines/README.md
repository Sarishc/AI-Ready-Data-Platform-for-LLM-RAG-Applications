# AI Data Platform Pipeline Orchestration

Production-ready Apache Airflow DAG for end-to-end AI data processing.

## 🏗️ Pipeline Architecture

```
ingest_sources → clean_documents → chunk_documents → generate_embeddings → store_vectors → update_lineage → validate_pipeline
```

## 📋 Pipeline Stages

### 1. **ingest_sources**
- **Purpose**: Load documents from configured sources
- **Inputs**: PDF files, email JSON exports
- **Outputs**: Standardized document objects
- **Retry**: 2 attempts, 2-minute delay

### 2. **clean_documents**
- **Purpose**: Clean and normalize text content
- **Inputs**: Raw document text
- **Outputs**: Cleaned text with metadata
- **Retry**: 2 attempts, default delay

### 3. **chunk_documents**
- **Purpose**: Split documents into optimal chunks
- **Inputs**: Cleaned document text
- **Outputs**: Text chunks with metadata
- **Retry**: 2 attempts, default delay

### 4. **generate_embeddings**
- **Purpose**: Generate vector embeddings for chunks
- **Inputs**: Text chunks
- **Outputs**: Vector embeddings
- **Retry**: 3 attempts, 5-minute delay (most resource-intensive)

### 5. **store_vectors**
- **Purpose**: Store embeddings in vector database
- **Inputs**: Embedding objects
- **Outputs**: Stored vectors with FAISS indices
- **Retry**: 2 attempts, default delay

### 6. **update_lineage**
- **Purpose**: Finalize metadata and lineage tracking
- **Inputs**: Pipeline execution data
- **Outputs**: Complete lineage records
- **Retry**: 1 attempt (lightweight task)

### 7. **validate_pipeline**
- **Purpose**: Final validation and success confirmation
- **Inputs**: Pipeline statistics
- **Outputs**: Success/failure status
- **Trigger**: ALL_SUCCESS (only runs if all previous tasks succeeded)

## 🔧 Configuration

### Airflow Variables (Production)

Set the `ai_data_pipeline_config` variable in Airflow UI with YAML content from `pipeline_config_template.yaml`.

### Environment Variables

```bash
export OPENAI_API_KEY="your-api-key-here"
```

### Local Development

Use `config/config.yaml` for local testing.

## 🚀 Running the Pipeline

### Full Pipeline Execution

```bash
# Using Airflow
airflow dags unpause ai_data_pipeline
airflow dags trigger ai_data_pipeline

# Using test runner (development)
python pipelines/test_pipeline.py
```

### Phase-by-Phase Testing

```bash
# Test ingestion only
python pipelines/test_pipeline.py --phase ingest

# Test embedding generation only
python pipelines/test_pipeline.py --phase embed
```

### Create Sample Data

```bash
python pipelines/test_pipeline.py --create-sample-data
```

## 📊 Monitoring & Observability

### Pipeline Metrics

- Documents processed count
- Chunks created count
- Embeddings generated count
- Success rate percentage
- Error count and details

### Logging

- Structured logging at each pipeline stage
- Batch ID tracking for correlation
- Error details with context
- Performance timing

### Data Quality Validation

- Referential integrity checks
- Content hash validation
- Statistical anomaly detection
- Orphaned record detection

## 🛠️ Development & Testing

### Test Data Setup

The pipeline includes automatic test data creation:

```bash
python pipelines/test_pipeline.py --create-sample-data
```

This creates:
- Sample email JSON files in `data/emails/`
- Compatible with ingestion modules from Phase 1

### Local Testing

```bash
# Full pipeline test
python pipelines/test_pipeline.py

# With custom config
python pipelines/test_pipeline.py --config my_config.yaml

# Verbose output
python pipelines/test_pipeline.py --verbose
```

### Integration Testing

```bash
# Test with actual data
cp real_data.pdf data/pdfs/
cp real_emails.json data/emails/
python pipelines/test_pipeline.py
```

## 🏭 Production Deployment

### Prerequisites

```bash
pip install apache-airflow>=2.7.0
pip install -r requirements.txt
```

### Configuration

1. **Set Airflow Variables**:
   ```bash
   airflow variables set ai_data_pipeline_config "$(cat pipeline_config_template.yaml)"
   ```

2. **Configure Connections** (if using external services):
   ```bash
   airflow connections add 'aws_default' --conn-type 'aws'
   airflow connections add 'gcp_default' --conn-type 'google_cloud_platform'
   ```

3. **Environment Variables**:
   ```bash
   export OPENAI_API_KEY="your-production-key"
   export AIRFLOW__CORE__EXECUTOR=LocalExecutor
   ```

### DAG Deployment

1. Copy `pipelines/airflow_dag.py` to your Airflow DAGs folder
2. Restart Airflow scheduler and webserver
3. Enable the DAG in Airflow UI

### Scaling Considerations

- **Batch Sizes**: Adjust `embedder.batch_size` based on API limits
- **Parallelism**: Configure `max_active_runs` and worker counts
- **Memory**: Monitor FAISS index size for large datasets
- **Storage**: Use external vector stores (Pinecone, Weaviate) for production scale

## 🔄 Idempotency & Reliability

### Idempotent Design

- **Safe Reruns**: All tasks can be safely rerun without data duplication
- **State Checking**: Pipeline checks for existing data before processing
- **Batch IDs**: Unique identifiers prevent conflicts across runs

### Error Handling

- **Task-Level Retries**: Configurable retry counts and delays
- **Partial Failures**: Individual document failures don't stop batch processing
- **Error Aggregation**: Comprehensive error collection and reporting
- **Graceful Degradation**: Pipeline continues with reduced success rate

### Recovery Procedures

```bash
# Manual retry of failed tasks
airflow tasks clear ai_data_pipeline -t failed_task

# Reprocess specific batch
airflow dags trigger ai_data_pipeline -c '{"batch_id": "failed_batch_123"}'

# Clean up failed data
python -c "from metadata import MetadataStore; store = MetadataStore(config); store.delete_document('failed_doc_id')"
```

## 📈 Performance Optimization

### Batch Processing

- Documents processed in configurable batches
- Memory-efficient chunk processing
- API rate limit management for embeddings

### Caching Strategy

- Embedding cache to avoid redundant API calls
- Metadata caching for frequently accessed data
- Index caching for vector search optimization

### Monitoring Dashboards

```python
# Example: Pipeline success rate over time
from metadata import MetadataStore
store = MetadataStore(config)
stats = store.get_statistics()
print(f"Pipeline Health: {stats}")
```

## 🔐 Security Considerations

### API Key Management

- Store API keys in Airflow connections or environment variables
- Never commit keys to version control
- Rotate keys regularly

### Data Privacy

- PII detection and masking (configurable)
- Audit trails for data access
- Secure deletion procedures

### Access Control

- Airflow role-based access control
- DAG-level permissions
- Audit logging for pipeline access

## 🚨 Troubleshooting

### Common Issues

1. **Import Errors**
   ```bash
   pip install -r requirements.txt
   python -c "import ingestion, processing, embeddings, metadata"
   ```

2. **Configuration Issues**
   ```bash
   python -c "import yaml; yaml.safe_load(open('config/config.yaml'))"
   ```

3. **Database Issues**
   ```bash
   # Check SQLite database
   sqlite3 data/lineage.db ".tables"
   sqlite3 data/lineage.db "SELECT COUNT(*) FROM documents;"
   ```

### Debug Mode

```bash
# Enable verbose logging
export AIRFLOW__LOGGING__LOGGING_LEVEL=DEBUG
python pipelines/test_pipeline.py --verbose
```

### Pipeline Validation

```python
from metadata import MetadataStore
store = MetadataStore(config)
quality_report = store.validate_data_quality()
print(f"Data Quality: {quality_report['overall_status']}")
```

## 📚 Advanced Usage

### Custom Data Sources

Extend the pipeline for new data sources:

```python
def ingest_custom_sources(pipeline_context):
    # Add custom ingestion logic
    custom_docs = load_custom_documents()
    pipeline_context['documents'].extend(custom_docs)
    return pipeline_context
```

### Custom Embeddings

Support new embedding models:

```python
def generate_custom_embeddings(pipeline_context):
    # Implement custom embedding logic
    custom_embeddings = generate_with_custom_model(pipeline_context['chunks'])
    return custom_embeddings
```

### Monitoring Integration

```python
def send_metrics_to_datadog(pipeline_context):
    # Send pipeline metrics to monitoring system
    stats = pipeline_context['stats']
    # datadog_metrics.send('pipeline.success_rate', stats['success_rate'])
```

---

**This pipeline represents production-grade data engineering for AI applications. It demonstrates the ability to build, deploy, and monitor complex data pipelines that power real-world RAG systems.** 🎯
