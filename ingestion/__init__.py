"""
Ingestion Module

This module handles data ingestion from various sources.
Supports multiple data formats and sources (PDFs, emails, APIs, databases, etc.)

Architecture:
- Each loader implements a common interface for consistent data extraction
- Loaders return standardized document objects with metadata
- Supports streaming for large datasets
"""

from .pdf_loader import PDFLoader
from .email_loader import EmailLoader
from .document_schema import create_document, validate_document
from .utils import setup_logging

__all__ = [
    "PDFLoader",
    "EmailLoader",
    "create_document",
    "validate_document",
    "setup_logging",
]

