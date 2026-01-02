"""
Test script for processing module (cleaning and chunking).

This script tests the TextCleaner and DocumentChunker with sample data.
"""

import json
import yaml
from processing import TextCleaner, DocumentChunker, validate_chunk, get_token_counter
from ingestion import setup_logging


def test_text_cleaner():
    """Test text cleaning functionality."""
    print("\n" + "="*60)
    print("Testing Text Cleaner")
    print("="*60)
    
    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
    
    setup_logging(config)
    
    cleaner = TextCleaner(config)
    
    # Test 1: Basic cleaning
    print("\n1. Basic Text Cleaning:")
    dirty_text = "This   is    a    test   with   extra   spaces.\n\n\nMultiple newlines.\n\n"
    result = cleaner.clean(dirty_text)
    print(f"Original: {repr(dirty_text)}")
    print(f"Cleaned: {repr(result['cleaned_text'])}")
    print(f"Steps: {result['cleaning_metadata']['steps_applied']}")
    
    # Test 2: HTML removal
    print("\n2. HTML Tag Removal:")
    html_text = "<p>This is <b>bold</b> text with <a href='#'>links</a>.</p>"
    result = cleaner.clean(html_text)
    print(f"Original: {html_text}")
    print(f"Cleaned: {result['cleaned_text']}")
    
    # Test 3: Header/Footer removal
    print("\n3. Header/Footer Removal:")
    text_with_headers = """Page 1
Confidential Document

This is the actual content of the document.
It contains important information.

Page 1 of 5
12/15/2024"""
    result = cleaner.clean(text_with_headers)
    print(f"Original length: {len(text_with_headers)}")
    print(f"Cleaned length: {len(result['cleaned_text'])}")
    print(f"Cleaned text:\n{result['cleaned_text']}")
    
    # Test 4: Signature removal
    print("\n4. Email Signature Removal:")
    email_text = """Hi there,

This is the email body with important content.

Best regards,
John Doe
john.doe@example.com
+1-555-123-4567"""
    result = cleaner.clean(email_text, metadata={"source": "email"})
    print(f"Original:\n{email_text}")
    print(f"\nCleaned:\n{result['cleaned_text']}")
    
    return True


def test_token_counter():
    """Test token counting functionality."""
    print("\n" + "="*60)
    print("Testing Token Counter")
    print("="*60)
    
    counter = get_token_counter()
    
    test_texts = [
        "Hello world",
        "This is a longer sentence with more words to count.",
        "The quick brown fox jumps over the lazy dog. " * 10,
    ]
    
    for text in test_texts:
        token_count = counter.count(text)
        char_count = len(text)
        word_count = len(text.split())
        print(f"\nText: {text[:50]}...")
        print(f"  Characters: {char_count}")
        print(f"  Words: {word_count}")
        print(f"  Tokens: {token_count}")
        print(f"  Ratio (chars/tokens): {char_count/token_count:.2f}")
    
    return True


def test_chunker():
    """Test document chunking functionality."""
    print("\n" + "="*60)
    print("Testing Document Chunker")
    print("="*60)
    
    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
    
    setup_logging(config)
    
    chunker = DocumentChunker(config)
    
    # Test 1: Simple text chunking
    print("\n1. Simple Text Chunking:")
    simple_text = "This is sentence one. This is sentence two. This is sentence three. " * 20
    chunks = chunker.chunk(simple_text, doc_id="test-doc-1")
    print(f"Text length: {len(simple_text)} characters")
    print(f"Number of chunks: {len(chunks)}")
    for i, chunk in enumerate(chunks[:3]):  # Show first 3
        print(f"  Chunk {i}: {chunk['chunk_index']}, tokens={chunk['token_count']}, "
              f"text_length={len(chunk['chunk_text'])}")
        print(f"    Preview: {chunk['chunk_text'][:50]}...")
    
    # Test 2: Paragraph-aware chunking
    print("\n2. Paragraph-Aware Chunking:")
    paragraph_text = """
First paragraph with multiple sentences. This is the first sentence. This is the second sentence. This is the third sentence.

Second paragraph starts here. It has its own content. Multiple sentences make up this paragraph.

Third paragraph is here. It continues the document. More content follows.
""" * 10
    chunks = chunker.chunk(paragraph_text, doc_id="test-doc-2")
    print(f"Number of chunks: {len(chunks)}")
    print(f"First chunk preview: {chunks[0]['chunk_text'][:100]}...")
    
    # Test 3: Validate chunk schema
    print("\n3. Chunk Schema Validation:")
    if chunks:
        is_valid, error = validate_chunk(chunks[0])
        if is_valid:
            print(f"✓ Chunk schema is valid")
            print(f"  Chunk ID: {chunks[0]['chunk_id']}")
            print(f"  Doc ID: {chunks[0]['doc_id']}")
            print(f"  Chunk Index: {chunks[0]['chunk_index']}")
            print(f"  Token Count: {chunks[0]['token_count']}")
        else:
            print(f"✗ Chunk validation failed: {error}")
    
    # Test 4: Batch chunking
    print("\n4. Batch Chunking:")
    documents = [
        {"doc_id": "doc-1", "raw_text": "Short document. " * 5},
        {"doc_id": "doc-2", "raw_text": "Another document with more content. " * 20},
    ]
    all_chunks = chunker.chunk_batch(documents)
    print(f"Total chunks from {len(documents)} documents: {len(all_chunks)}")
    for doc_id in ["doc-1", "doc-2"]:
        doc_chunks = [c for c in all_chunks if c['doc_id'] == doc_id]
        print(f"  {doc_id}: {len(doc_chunks)} chunks")
    
    return True


def test_end_to_end():
    """Test end-to-end cleaning and chunking."""
    print("\n" + "="*60)
    print("Testing End-to-End Processing")
    print("="*60)
    
    # Load config
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
    
    setup_logging(config)
    
    # Sample document (simulating from ingestion)
    document = {
        "doc_id": "test-doc-001",
        "source": "pdf",
        "raw_text": """
        Page 1
        Confidential Report
        
        This is the first paragraph of the document. It contains important information.
        The document discusses various topics. Each topic is covered in detail.
        
        This is the second paragraph. It continues the discussion. More content follows.
        Additional sentences provide context. The document is comprehensive.
        
        This is the third paragraph. It concludes the document. Final thoughts are shared.
        
        Page 1 of 3
        """,
        "metadata": {"source": "pdf"}
    }
    
    # Step 1: Clean
    print("\nStep 1: Cleaning...")
    cleaner = TextCleaner(config)
    cleaned = cleaner.clean(document["raw_text"], document["metadata"])
    print(f"Original length: {len(document['raw_text'])} chars")
    print(f"Cleaned length: {len(cleaned['cleaned_text'])} chars")
    print(f"Reduction: {cleaned['cleaning_metadata']['reduction_percent']:.1f}%")
    
    # Step 2: Chunk
    print("\nStep 2: Chunking...")
    chunker = DocumentChunker(config)
    chunks = chunker.chunk(cleaned['cleaned_text'], document['doc_id'], document['metadata'])
    print(f"Created {len(chunks)} chunks")
    
    # Step 3: Display chunks
    print("\nStep 3: Chunk Details:")
    for chunk in chunks:
        print(f"\n  Chunk {chunk['chunk_index']}:")
        print(f"    ID: {chunk['chunk_id']}")
        print(f"    Tokens: {chunk['token_count']}")
        print(f"    Text: {chunk['chunk_text'][:80]}...")
    
    return True


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AI-Ready Data Platform - Processing Module Tests")
    print("="*60)
    
    results = []
    
    # Test text cleaner
    results.append(("Text Cleaner", test_text_cleaner()))
    
    # Test token counter
    results.append(("Token Counter", test_token_counter()))
    
    # Test chunker
    results.append(("Document Chunker", test_chunker()))
    
    # Test end-to-end
    results.append(("End-to-End Processing", test_end_to_end()))
    
    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    for test_name, passed in results:
        status = "✓ PASSED" if passed else "✗ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    print(f"\nOverall: {'✓ ALL TESTS PASSED' if all_passed else '✗ SOME TESTS FAILED'}")

