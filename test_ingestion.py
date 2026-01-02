"""
Test script for ingestion module.

This script tests the PDF and Email loaders with sample data.
Run this after setting up the environment to verify the implementation.
"""

import json
import yaml
from ingestion import PDFLoader, EmailLoader, setup_logging, validate_document


def test_email_loader():
    """Test email loader with example JSON."""
    print("\n" + "="*60)
    print("Testing Email Loader")
    print("="*60)
    
    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
    
    setup_logging(config)
    
    # Test with example emails
    email_loader = EmailLoader(config)
    
    try:
        documents = email_loader.load_from_json("data/example_emails.json")
        
        print(f"\n✓ Successfully loaded {len(documents)} email documents\n")
        
        for i, doc in enumerate(documents, 1):
            print(f"Email {i}:")
            print(f"  Doc ID: {doc['doc_id']}")
            print(f"  Source: {doc['source']}")
            print(f"  Author: {doc['author']}")
            print(f"  Subject: {doc['metadata'].get('subject', 'N/A')}")
            print(f"  Created: {doc['created_at']}")
            print(f"  Text length: {len(doc['raw_text'])} chars")
            
            # Validate document
            is_valid, error = validate_document(doc)
            if is_valid:
                print(f"  ✓ Document is valid")
            else:
                print(f"  ✗ Validation error: {error}")
            print()
        
        return True
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_document_schema():
    """Test document schema creation and validation."""
    print("\n" + "="*60)
    print("Testing Document Schema")
    print("="*60)
    
    from ingestion import create_document
    
    # Test valid document
    doc = create_document(
        source="pdf",
        raw_text="This is test content.",
        author="Test Author",
        created_at="2024-01-15T10:30:00",
        metadata={"test": True}
    )
    
    print("\nCreated document:")
    print(json.dumps(doc, indent=2))
    
    is_valid, error = validate_document(doc)
    if is_valid:
        print("\n✓ Document validation passed")
    else:
        print(f"\n✗ Document validation failed: {error}")
    
    # Test invalid document
    invalid_doc = {"source": "pdf", "raw_text": ""}
    is_valid, error = validate_document(invalid_doc)
    if not is_valid:
        print(f"\n✓ Correctly rejected invalid document: {error}")
    
    return True


def test_pdf_loader_structure():
    """Test PDF loader initialization (without actual PDF files)."""
    print("\n" + "="*60)
    print("Testing PDF Loader Structure")
    print("="*60)
    
    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
    
    setup_logging(config)
    
    try:
        pdf_loader = PDFLoader(config)
        print("\n✓ PDFLoader initialized successfully")
        print(f"  OCR enabled: {pdf_loader.ocr_enabled}")
        print(f"  OCR language: {pdf_loader.ocr_language}")
        return True
    except Exception as e:
        print(f"\n✗ Error initializing PDFLoader: {e}")
        return False


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AI-Ready Data Platform - Ingestion Module Tests")
    print("="*60)
    
    results = []
    
    # Test document schema
    results.append(("Document Schema", test_document_schema()))
    
    # Test email loader
    results.append(("Email Loader", test_email_loader()))
    
    # Test PDF loader structure
    results.append(("PDF Loader Structure", test_pdf_loader_structure()))
    
    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    print(f"\nOverall: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")

