"""
Document Chunking

Purpose:
    Splits documents into optimal chunks for embedding and retrieval.

Responsibilities:
    - Split documents into semantically meaningful chunks
    - Respect document structure (paragraphs, sections, headers)
    - Handle chunk size limits (token/character counts)
    - Implement overlap strategies to preserve context
    - Support sentence-aware chunking
    - Preserve chunk metadata (source, position, relationships)
"""

import re
import logging
from typing import Dict, List, Optional, Any

from .chunk_schema import create_chunk, validate_chunk
from .token_counter import TokenCounter

logger = logging.getLogger(__name__)


class DocumentChunker:
    """
    Splits documents into chunks optimized for embedding.
    
    Implements sentence-aware chunking to balance
    chunk size, semantic coherence, and retrieval effectiveness.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize chunker with configuration.
        
        Args:
            config: Configuration dictionary with chunking parameters.
                   Expected structure:
                   {
                       "processing": {
                           "chunking": {
                               "strategy": "recursive",
                               "chunk_size": 1000,
                               "chunk_overlap": 200,
                               "respect_sentence_boundaries": true,
                               "respect_paragraph_boundaries": true,
                               "min_chunk_size": 100
                           }
                       }
                   }
        """
        chunking_config = config.get("processing", {}).get("chunking", {})
        
        self.strategy = chunking_config.get("strategy", "recursive")
        self.chunk_size = chunking_config.get("chunk_size", 1000)
        self.chunk_overlap = chunking_config.get("chunk_overlap", 200)
        self.respect_sentence_boundaries = chunking_config.get("respect_sentence_boundaries", True)
        self.respect_paragraph_boundaries = chunking_config.get("respect_paragraph_boundaries", True)
        self.min_chunk_size = chunking_config.get("min_chunk_size", 100)
        
        # Initialize token counter
        self.token_counter = TokenCounter()
        
        # Determine if chunk_size is in tokens or characters
        # If chunk_size > 500, assume tokens; otherwise assume characters
        self.use_tokens = self.chunk_size > 500
        
        logger.info(
            f"DocumentChunker initialized: strategy={self.strategy}, "
            f"chunk_size={self.chunk_size} ({'tokens' if self.use_tokens else 'chars'}), "
            f"overlap={self.chunk_overlap}, "
            f"sentence_boundaries={self.respect_sentence_boundaries}"
        )
    
    def chunk(self, text: str, doc_id: str, metadata: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Split document into chunks.
        
        Args:
            text: Document text to chunk
            doc_id: Source document ID
            metadata: Document metadata
            
        Returns:
            List of chunk dictionaries with text and metadata
        """
        if not text or not text.strip():
            logger.warning(f"Empty text provided for document {doc_id}")
            return []
        
        if self.strategy == "recursive" or self.respect_sentence_boundaries:
            chunks = self._chunk_recursive_sentence_aware(text, doc_id, metadata)
        else:
            chunks = self._chunk_fixed_size(text, doc_id, metadata)
        
        # Validate all chunks
        validated_chunks = []
        for chunk in chunks:
            is_valid, error = validate_chunk(chunk)
            if is_valid:
                validated_chunks.append(chunk)
            else:
                logger.warning(f"Invalid chunk skipped: {error}")
        
        logger.info(f"Created {len(validated_chunks)} chunks for document {doc_id}")
        return validated_chunks
    
    def chunk_batch(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Chunk multiple documents in batch.
        
        Args:
            documents: List of document dictionaries (must have 'doc_id' and 'raw_text' or 'cleaned_text')
            
        Returns:
            List of all chunks from all documents
        """
        all_chunks = []
        
        for doc in documents:
            doc_id = doc.get("doc_id", "unknown")
            # Prefer cleaned_text, fallback to raw_text
            text = doc.get("cleaned_text") or doc.get("raw_text", "")
            metadata = doc.get("metadata", {})
            
            try:
                chunks = self.chunk(text, doc_id, metadata)
                all_chunks.extend(chunks)
            except Exception as e:
                logger.error(f"Failed to chunk document {doc_id}: {str(e)}", exc_info=True)
        
        logger.info(f"Batch chunking complete: {len(all_chunks)} total chunks from {len(documents)} documents")
        return all_chunks
    
    def _chunk_recursive_sentence_aware(self, text: str, doc_id: str, metadata: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Chunk text recursively, respecting sentence and paragraph boundaries.
        
        This method:
        1. Splits by paragraphs first
        2. Then splits by sentences if needed
        3. Respects token/character limits
        4. Applies overlap between chunks
        """
        chunks = []
        
        # Step 1: Split by paragraphs
        paragraphs = self._split_paragraphs(text)
        
        current_chunk_text = ""
        current_chunk_index = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            # Check if adding this paragraph would exceed chunk size
            test_chunk = (current_chunk_text + "\n\n" + para).strip() if current_chunk_text else para
            test_size = self._get_size(test_chunk)
            
            if test_size <= self.chunk_size:
                # Add paragraph to current chunk
                current_chunk_text = test_chunk
            else:
                # Current chunk is full, save it and start new one
                if current_chunk_text:
                    chunk = self._create_chunk(
                        current_chunk_text, doc_id, current_chunk_index, metadata
                    )
                    chunks.append(chunk)
                    current_chunk_index += 1
                
                # Handle paragraph that's too large
                if self._get_size(para) > self.chunk_size:
                    # Split paragraph by sentences
                    para_chunks = self._split_large_paragraph(para, doc_id, current_chunk_index, metadata)
                    chunks.extend(para_chunks)
                    current_chunk_index += len(para_chunks)
                    current_chunk_text = ""
                else:
                    # Start new chunk with this paragraph
                    current_chunk_text = para
        
        # Add final chunk
        if current_chunk_text:
            chunk = self._create_chunk(
                current_chunk_text, doc_id, current_chunk_index, metadata
            )
            chunks.append(chunk)
        
        # Apply overlap between chunks
        if self.chunk_overlap > 0 and len(chunks) > 1:
            chunks = self._apply_overlap(chunks)
        
        return chunks
    
    def _chunk_fixed_size(self, text: str, doc_id: str, metadata: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Chunk text using fixed-size approach (simpler, less semantic).
        
        Args:
            text: Text to chunk
            doc_id: Document ID
            metadata: Document metadata
            
        Returns:
            List of chunks
        """
        chunks = []
        chunk_index = 0
        
        # Split by character count
        char_size = self.chunk_size if not self.use_tokens else self.chunk_size * 4  # Approximate
        
        for i in range(0, len(text), char_size - self.chunk_overlap):
            chunk_text = text[i:i + char_size].strip()
            
            if len(chunk_text) >= self.min_chunk_size:
                chunk = self._create_chunk(chunk_text, doc_id, chunk_index, metadata)
                chunks.append(chunk)
                chunk_index += 1
        
        return chunks
    
    def _split_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs."""
        if self.respect_paragraph_boundaries:
            # Split on double newlines
            paragraphs = re.split(r'\n\s*\n', text)
            return [p.strip() for p in paragraphs if p.strip()]
        else:
            return [text]
    
    def _split_large_paragraph(self, para: str, doc_id: str, start_index: int, metadata: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Split a large paragraph into smaller chunks by sentences."""
        sentences = self._split_sentences(para)
        chunks = []
        current_chunk_text = ""
        chunk_index = start_index
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            test_chunk = (current_chunk_text + " " + sentence).strip() if current_chunk_text else sentence
            test_size = self._get_size(test_chunk)
            
            if test_size <= self.chunk_size:
                current_chunk_text = test_chunk
            else:
                # Save current chunk
                if current_chunk_text and self._get_size(current_chunk_text) >= self.min_chunk_size:
                    chunk = self._create_chunk(current_chunk_text, doc_id, chunk_index, metadata)
                    chunks.append(chunk)
                    chunk_index += 1
                
                # Handle sentence that's too large
                if self._get_size(sentence) > self.chunk_size:
                    # Split by words as last resort
                    words = sentence.split()
                    word_chunk = ""
                    for word in words:
                        test = (word_chunk + " " + word).strip() if word_chunk else word
                        if self._get_size(test) <= self.chunk_size:
                            word_chunk = test
                        else:
                            if word_chunk and self._get_size(word_chunk) >= self.min_chunk_size:
                                chunk = self._create_chunk(word_chunk, doc_id, chunk_index, metadata)
                                chunks.append(chunk)
                                chunk_index += 1
                            word_chunk = word
                    
                    if word_chunk:
                        current_chunk_text = word_chunk
                else:
                    current_chunk_text = sentence
        
        # Add final chunk
        if current_chunk_text and self._get_size(current_chunk_text) >= self.min_chunk_size:
            chunk = self._create_chunk(current_chunk_text, doc_id, chunk_index, metadata)
            chunks.append(chunk)
        
        return chunks
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        if not self.respect_sentence_boundaries:
            return [text]
        
        # Pattern to match sentence endings
        # Matches: . ! ? followed by space and capital letter or end of string
        sentence_pattern = r'(?<=[.!?])\s+(?=[A-Z])|(?<=[.!?])\s*$'
        sentences = re.split(sentence_pattern, text)
        
        # Clean up sentences
        cleaned = [s.strip() for s in sentences if s.strip()]
        
        # If no sentences found, return whole text
        return cleaned if cleaned else [text]
    
    def _get_size(self, text: str) -> int:
        """Get size of text (tokens or characters)."""
        if self.use_tokens:
            return self.token_counter.count(text)
        else:
            return len(text)
    
    def _create_chunk(self, chunk_text: str, doc_id: str, chunk_index: int, metadata: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Create a chunk dictionary with metadata."""
        token_count = self.token_counter.count(chunk_text)
        
        chunk_metadata = {
            **(metadata or {}),
            "chunk_size_chars": len(chunk_text),
            "chunk_size_tokens": token_count,
        }
        
        return create_chunk(
            doc_id=doc_id,
            chunk_text=chunk_text,
            chunk_index=chunk_index,
            token_count=token_count,
            metadata=chunk_metadata
        )
    
    def _apply_overlap(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply overlap between chunks to preserve context."""
        if len(chunks) <= 1:
            return chunks
        
        overlapped_chunks = []
        
        for i, chunk in enumerate(chunks):
            chunk_text = chunk["chunk_text"]
            
            # Add overlap from previous chunk
            if i > 0:
                prev_chunk_text = chunks[i-1]["chunk_text"]
                overlap_text = self._get_overlap_text(prev_chunk_text, self.chunk_overlap)
                if overlap_text:
                    chunk_text = overlap_text + " " + chunk_text
            
            # Add overlap to next chunk (prepare)
            if i < len(chunks) - 1:
                next_chunk_text = chunks[i+1]["chunk_text"]
                overlap_text = self._get_overlap_text(chunk_text, self.chunk_overlap)
                # This will be handled in next iteration
            
            # Update chunk with overlapped text
            overlapped_chunk = chunk.copy()
            overlapped_chunk["chunk_text"] = chunk_text
            overlapped_chunk["token_count"] = self.token_counter.count(chunk_text)
            overlapped_chunks.append(overlapped_chunk)
        
        return overlapped_chunks
    
    def _get_overlap_text(self, text: str, overlap_size: int) -> str:
        """Get overlap text from the end of a chunk."""
        if self.use_tokens:
            # Get tokens and take last N tokens
            tokens = self.token_counter.encoding.encode(text) if self.token_counter.encoding else []
            overlap_tokens = tokens[-overlap_size:] if len(tokens) > overlap_size else tokens
            if self.token_counter.encoding:
                return self.token_counter.encoding.decode(overlap_tokens)
            else:
                # Fallback: approximate
                words = text.split()
                overlap_words = words[-int(overlap_size * 0.75):] if len(words) > overlap_size else words
                return " ".join(overlap_words)
        else:
            # Get last N characters
            return text[-overlap_size:] if len(text) > overlap_size else text
