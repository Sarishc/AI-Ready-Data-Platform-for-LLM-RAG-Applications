"""
Example Usage of Ingestion Module

This script demonstrates how to use the PDF and Email loaders.
"""

import yaml
import json
from ingestion import PDFLoader, EmailLoader, setup_logging


def load_config(config_path: str = "config/config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def example_pdf_ingestion():
    """Example: Ingest PDF documents."""
    print("\n=== PDF Ingestion Example ===\n")
    
    # Load configuration
    config = load_config()
    setup_logging(config)
    
    # Initialize PDF loader
    pdf_loader = PDFLoader(config)
    
    # Example: Load a single PDF
    # pdf_path = "data/sample.pdf"
    # try:
    #     document = pdf_loader.load(pdf_path)
    #     print(f"Document ID: {document['doc_id']}")
    #     print(f"Source: {document['source']}")
    #     print(f"Author: {document['author']}")
    #     print(f"Text length: {len(document['raw_text'])} characters")
    #     print(f"Metadata: {json.dumps(document['metadata'], indent=2)}")
    # except Exception as e:
    #     print(f"Error: {e}")
    
    # Example: Load multiple PDFs
    # pdf_paths = ["data/doc1.pdf", "data/doc2.pdf"]
    # documents = pdf_loader.load_batch(pdf_paths)
    # print(f"\nLoaded {len(documents)} documents")


def example_email_ingestion():
    """Example: Ingest email documents from JSON export."""
    print("\n=== Email Ingestion Example ===\n")
    
    # Load configuration
    config = load_config()
    setup_logging(config)
    
    # Initialize email loader
    email_loader = EmailLoader(config)
    
    # Example: Load emails from JSON export
    # json_path = "data/emails_export.json"
    # try:
    #     documents = email_loader.load_from_json(json_path)
    #     print(f"Loaded {len(documents)} email documents")
    #     
    #     for doc in documents:
    #         print(f"\nDocument ID: {doc['doc_id']}")
    #         print(f"Subject: {doc['metadata'].get('subject', 'N/A')}")
    #         print(f"From: {doc['author']}")
    #         print(f"Text length: {len(doc['raw_text'])} characters")
    # except Exception as e:
    #     print(f"Error: {e}")


def example_unified_schema():
    """Example: Show unified document schema."""
    print("\n=== Unified Document Schema Example ===\n")
    
    from ingestion import create_document
    
    # Create a sample document
    doc = create_document(
        source="pdf",
        raw_text="This is sample text content.",
        author="John Doe",
        created_at="2024-01-15T10:30:00",
        metadata={"file_name": "sample.pdf", "page_count": 5}
    )
    
    print("Sample Document Schema:")
    print(json.dumps(doc, indent=2))


if __name__ == "__main__":
    print("AI-Ready Data Platform - Ingestion Examples")
    print("=" * 50)
    
    # Show unified schema
    example_unified_schema()
    
    # Uncomment to run actual ingestion examples
    # example_pdf_ingestion()
    # example_email_ingestion()

