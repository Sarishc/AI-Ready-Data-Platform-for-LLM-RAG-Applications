"""
Example Usage of Processing Module

This script demonstrates how to use the TextCleaner and DocumentChunker.
"""

import yaml
import json
from ingestion import PDFLoader, EmailLoader, setup_logging
from processing import TextCleaner, DocumentChunker


def load_config(config_path: str = "config/config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def example_cleaning():
    """Example: Clean text content."""
    print("\n=== Text Cleaning Example ===\n")
    
    config = load_config()
    setup_logging(config)
    
    cleaner = TextCleaner(config)
    
    # Sample dirty text
    dirty_text = """
    <html>
    <body>
    <p>This is a document with   extra   spaces.</p>
    <p>Multiple    newlines\n\n\nhere.</p>
    </body>
    </html>
    
    Page 1
    Confidential
    
    This is the actual content.
    """
    
    result = cleaner.clean(dirty_text)
    
    print("Original Text:")
    print(dirty_text)
    print("\nCleaned Text:")
    print(result['cleaned_text'])
    print("\nCleaning Metadata:")
    print(json.dumps(result['cleaning_metadata'], indent=2))


def example_chunking():
    """Example: Chunk document text."""
    print("\n=== Document Chunking Example ===\n")
    
    config = load_config()
    setup_logging(config)
    
    chunker = DocumentChunker(config)
    
    # Sample document text
    document_text = """
    This is the first paragraph of a document. It contains multiple sentences.
    Each sentence provides information. The paragraph is complete.
    
    This is the second paragraph. It continues the document. More content follows.
    Additional sentences are included. The paragraph structure is maintained.
    
    This is the third paragraph. It concludes the document. Final thoughts are shared.
    The document is now complete. All paragraphs have been processed.
    """ * 5  # Repeat to make it longer
    
    doc_id = "example-doc-001"
    chunks = chunker.chunk(document_text, doc_id)
    
    print(f"Document ID: {doc_id}")
    print(f"Original text length: {len(document_text)} characters")
    print(f"Number of chunks created: {len(chunks)}\n")
    
    for i, chunk in enumerate(chunks, 1):
        print(f"Chunk {i}:")
        print(f"  ID: {chunk['chunk_id']}")
        print(f"  Index: {chunk['chunk_index']}")
        print(f"  Tokens: {chunk['token_count']}")
        print(f"  Text preview: {chunk['chunk_text'][:80]}...")
        print()


def example_end_to_end():
    """Example: Complete pipeline from ingestion to chunking."""
    print("\n=== End-to-End Processing Example ===\n")
    
    config = load_config()
    setup_logging(config)
    
    # Step 1: Ingest (simulated - using sample text)
    print("Step 1: Simulating document ingestion...")
    document = {
        "doc_id": "example-doc-002",
        "source": "pdf",
        "raw_text": """
        Page 1
        Quarterly Report Q4 2024
        
        Executive Summary
        This quarter showed significant growth. Revenue increased by 15%.
        Market expansion was successful. Three new markets were entered.
        
        Financial Results
        Total revenue reached $10 million. Operating expenses were controlled.
        Profit margins improved. Cash flow remained positive.
        
        Page 1 of 5
        """,
        "metadata": {"source": "pdf", "title": "Quarterly Report"}
    }
    print(f"✓ Ingested document: {document['doc_id']}")
    
    # Step 2: Clean
    print("\nStep 2: Cleaning text...")
    cleaner = TextCleaner(config)
    cleaned_result = cleaner.clean(document["raw_text"], document["metadata"])
    document["cleaned_text"] = cleaned_result["cleaned_text"]
    print(f"✓ Cleaned text (reduced by {cleaned_result['cleaning_metadata']['reduction_percent']:.1f}%)")
    
    # Step 3: Chunk
    print("\nStep 3: Chunking document...")
    chunker = DocumentChunker(config)
    chunks = chunker.chunk(document["cleaned_text"], document["doc_id"], document["metadata"])
    print(f"✓ Created {len(chunks)} chunks")
    
    # Step 4: Display results
    print("\nStep 4: Chunk Summary:")
    for chunk in chunks:
        print(f"\n  Chunk {chunk['chunk_index']}:")
        print(f"    Tokens: {chunk['token_count']}")
        print(f"    Preview: {chunk['chunk_text'][:100]}...")


if __name__ == "__main__":
    print("AI-Ready Data Platform - Processing Examples")
    print("=" * 50)
    
    # Uncomment to run examples
    example_cleaning()
    example_chunking()
    example_end_to_end()

