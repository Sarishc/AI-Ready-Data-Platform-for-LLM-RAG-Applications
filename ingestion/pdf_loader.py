"""
PDF Document Loader

Purpose:
    Extracts text and metadata from PDF files for downstream processing.

Responsibilities:
    - Parse PDF files (single or batch)
    - Extract text content with page-level granularity
    - Extract metadata (title, author, creation date, etc.)
    - Handle encrypted/protected PDFs
    - Support OCR for scanned PDFs (optional)
"""

import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import pdfplumber
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .document_schema import create_document, validate_document

logger = logging.getLogger(__name__)


class PDFLoader:
    """
    Loads and extracts content from PDF documents.
    
    This class implements the document loader interface for PDF files.
    It handles various PDF formats and extraction strategies.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize PDF loader with configuration.
        
        Args:
            config: Configuration dictionary with PDF extraction settings.
                   Expected keys:
                   - ocr_enabled: bool (default: False)
                   - ocr_language: str (default: "eng")
                   - extract_images: bool (default: False)
        """
        self.config = config.get("ingestion", {}).get("pdf", {})
        self.ocr_enabled = self.config.get("ocr_enabled", False)
        self.ocr_language = self.config.get("ocr_language", "eng")
        self.extract_images = self.config.get("extract_images", False)
        
        logger.info(f"PDFLoader initialized: OCR={self.ocr_enabled}, Language={self.ocr_language}")
    
    def load(self, file_path: str) -> Dict[str, Any]:
        """
        Load a single PDF file and extract content.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            Standardized document dictionary with text content and metadata
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file is not a valid PDF
        """
        if not os.path.exists(file_path):
            error_msg = f"PDF file not found: {file_path}"
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)
        
        if not file_path.lower().endswith('.pdf'):
            error_msg = f"File is not a PDF: {file_path}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        try:
            # Extract text using pdfplumber (better text extraction)
            raw_text = self._extract_text_pdfplumber(file_path)
            
            # Extract metadata using pypdf (better metadata extraction)
            metadata = self._extract_metadata(file_path)
            
            # Combine text from all pages
            full_text = "\n\n".join(raw_text) if isinstance(raw_text, list) else raw_text
            
            # Create standardized document
            document = create_document(
                source="pdf",
                raw_text=full_text,
                author=metadata.get("author", ""),
                created_at=metadata.get("creation_date", ""),
                metadata={
                    "file_path": file_path,
                    "file_name": os.path.basename(file_path),
                    "file_size": os.path.getsize(file_path),
                    "page_count": metadata.get("page_count", 0),
                    "title": metadata.get("title", ""),
                    "subject": metadata.get("subject", ""),
                    "producer": metadata.get("producer", ""),
                    "creator": metadata.get("creator", ""),
                    "extraction_method": "pdfplumber"
                }
            )
            
            # Validate document
            is_valid, error = validate_document(document)
            if not is_valid:
                logger.error(f"Document validation failed: {error}")
                raise ValueError(f"Invalid document: {error}")
            
            logger.info(f"Successfully loaded PDF: {file_path} ({len(full_text)} characters)")
            return document
            
        except PdfReadError as e:
            error_msg = f"Failed to read PDF (corrupted or encrypted): {file_path} - {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg) from e
        except Exception as e:
            error_msg = f"Unexpected error loading PDF: {file_path} - {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def load_batch(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """
        Load multiple PDF files in batch.
        
        Args:
            file_paths: List of PDF file paths
            
        Returns:
            List of standardized document dictionaries.
            Failed documents are logged but not included in results.
        """
        documents = []
        failed_files = []
        
        logger.info(f"Starting batch load of {len(file_paths)} PDF files")
        
        for file_path in file_paths:
            try:
                document = self.load(file_path)
                documents.append(document)
            except Exception as e:
                failed_files.append((file_path, str(e)))
                logger.warning(f"Failed to load PDF: {file_path} - {str(e)}")
        
        success_count = len(documents)
        failure_count = len(failed_files)
        
        logger.info(
            f"Batch load complete: {success_count} succeeded, {failure_count} failed"
        )
        
        if failed_files:
            logger.warning(f"Failed files: {[f[0] for f in failed_files]}")
        
        return documents
    
    def _extract_text_pdfplumber(self, file_path: str) -> str:
        """
        Extract text from PDF using pdfplumber.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text as string
        """
        try:
            text_pages = []
            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    try:
                        page_text = page.extract_text()
                        if page_text:
                            text_pages.append(page_text)
                    except Exception as e:
                        logger.warning(
                            f"Failed to extract text from page {page_num} in {file_path}: {str(e)}"
                        )
                        continue
            
            if not text_pages:
                logger.warning(f"No text extracted from PDF: {file_path}")
                return ""
            
            return "\n\n".join(text_pages)
            
        except Exception as e:
            logger.error(f"pdfplumber extraction failed for {file_path}: {str(e)}")
            # Fallback to pypdf
            return self._extract_text_pypdf(file_path)
    
    def _extract_text_pypdf(self, file_path: str) -> str:
        """
        Extract text from PDF using pypdf (fallback method).
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text as string
        """
        try:
            reader = PdfReader(file_path)
            text_pages = []
            
            for page_num, page in enumerate(reader.pages, start=1):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_pages.append(page_text)
                except Exception as e:
                    logger.warning(
                        f"Failed to extract text from page {page_num} in {file_path}: {str(e)}"
                    )
                    continue
            
            return "\n\n".join(text_pages) if text_pages else ""
            
        except Exception as e:
            logger.error(f"pypdf extraction failed for {file_path}: {str(e)}")
            raise
    
    def _extract_metadata(self, file_path: str) -> Dict[str, Any]:
        """
        Extract metadata from PDF file.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Dictionary with PDF metadata
        """
        metadata = {
            "page_count": 0,
            "title": "",
            "author": "",
            "subject": "",
            "creator": "",
            "producer": "",
            "creation_date": "",
        }
        
        try:
            reader = PdfReader(file_path)
            metadata["page_count"] = len(reader.pages)
            
            if reader.metadata:
                pdf_metadata = reader.metadata
                metadata["title"] = pdf_metadata.get("/Title", "")
                metadata["author"] = pdf_metadata.get("/Author", "")
                metadata["subject"] = pdf_metadata.get("/Subject", "")
                metadata["creator"] = pdf_metadata.get("/Creator", "")
                metadata["producer"] = pdf_metadata.get("/Producer", "")
                
                # Handle creation date
                creation_date = pdf_metadata.get("/CreationDate", "")
                if creation_date:
                    try:
                        # PDF dates are in format: D:YYYYMMDDHHmmSSOHH'mm
                        if creation_date.startswith("D:"):
                            date_str = creation_date[2:]
                            if len(date_str) >= 8:
                                year = date_str[:4]
                                month = date_str[4:6]
                                day = date_str[6:8]
                                metadata["creation_date"] = f"{year}-{month}-{day}"
                    except Exception as e:
                        logger.warning(f"Failed to parse creation date: {creation_date} - {str(e)}")
                        metadata["creation_date"] = ""
            
        except Exception as e:
            logger.warning(f"Failed to extract metadata from {file_path}: {str(e)}")
        
        return metadata
