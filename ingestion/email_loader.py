"""
Email Document Loader

Purpose:
    Extracts text and metadata from email messages (JSON export format).

Responsibilities:
    - Parse email JSON exports
    - Extract email content (subject, body, attachments)
    - Parse email headers and metadata
    - Handle HTML and plain text email formats
    - Support batch processing of email exports
"""

import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from email.utils import parsedate_to_datetime, parseaddr
import html2text

from .document_schema import create_document, validate_document

logger = logging.getLogger(__name__)


class EmailLoader:
    """
    Loads and extracts content from email messages.
    
    This class implements the document loader interface for email sources.
    Supports JSON export format for email ingestion.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize email loader with configuration.
        
        Args:
            config: Configuration dictionary with email settings.
                   Expected keys:
                   - ingestion.email (optional settings)
        """
        self.config = config.get("ingestion", {}).get("email", {})
        self.html_converter = html2text.HTML2Text()
        self.html_converter.ignore_links = False
        self.html_converter.ignore_images = True
        self.html_converter.body_width = 0  # Don't wrap lines
        
        logger.info("EmailLoader initialized")
    
    def load_from_json(self, json_path: str) -> List[Dict[str, Any]]:
        """
        Load emails from a JSON export file.
        
        Expected JSON format:
        {
            "emails": [
                {
                    "subject": "...",
                    "from": "...",
                    "to": "...",
                    "date": "...",
                    "body": "...",
                    "body_html": "...",
                    "attachments": [...]
                }
            ]
        }
        
        Or a single email object or array of email objects.
        
        Args:
            json_path: Path to JSON file containing email export
            
        Returns:
            List of standardized document dictionaries
        """
        if not os.path.exists(json_path):
            error_msg = f"Email JSON file not found: {json_path}"
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle different JSON structures
            if isinstance(data, list):
                emails = data
            elif isinstance(data, dict):
                if "emails" in data:
                    emails = data["emails"]
                elif "email" in data:
                    emails = [data["email"]]
                else:
                    # Assume the dict itself is an email
                    emails = [data]
            else:
                raise ValueError(f"Unexpected JSON structure in {json_path}")
            
            logger.info(f"Found {len(emails)} emails in JSON file: {json_path}")
            
            documents = []
            failed_emails = []
            
            for idx, email_data in enumerate(emails):
                try:
                    document = self._process_email(email_data, source_file=json_path, email_index=idx)
                    documents.append(document)
                except Exception as e:
                    failed_emails.append((idx, str(e)))
                    logger.warning(f"Failed to process email {idx} from {json_path}: {str(e)}")
            
            success_count = len(documents)
            failure_count = len(failed_emails)
            
            logger.info(
                f"Email JSON load complete: {success_count} succeeded, {failure_count} failed"
            )
            
            if failed_emails:
                logger.warning(f"Failed email indices: {[f[0] for f in failed_emails]}")
            
            return documents
            
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON in email file: {json_path} - {str(e)}"
            logger.error(error_msg)
            raise ValueError(error_msg) from e
        except Exception as e:
            error_msg = f"Unexpected error loading email JSON: {json_path} - {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def load_from_file(self, file_path: str) -> Dict[str, Any]:
        """
        Load a single email from file (supports JSON format).
        
        Args:
            file_path: Path to email file (JSON format)
            
        Returns:
            Standardized document dictionary
        """
        if file_path.lower().endswith('.json'):
            documents = self.load_from_json(file_path)
            if not documents:
                raise ValueError(f"No valid emails found in {file_path}")
            return documents[0]
        else:
            raise ValueError(f"Unsupported email file format: {file_path}")
    
    def _process_email(self, email_data: Dict[str, Any], source_file: str, email_index: int) -> Dict[str, Any]:
        """
        Process a single email dictionary into standardized document format.
        
        Args:
            email_data: Email data dictionary
            source_file: Source file path
            email_index: Index of email in source file
            
        Returns:
            Standardized document dictionary
        """
        # Extract text content (prefer plain text, fallback to HTML)
        raw_text = self._extract_email_text(email_data)
        
        # Extract metadata
        author = self._extract_author(email_data)
        created_at = self._extract_date(email_data)
        
        # Build metadata
        metadata = {
            "source_file": source_file,
            "email_index": email_index,
            "subject": email_data.get("subject", ""),
            "from": email_data.get("from", ""),
            "to": email_data.get("to", ""),
            "cc": email_data.get("cc", ""),
            "bcc": email_data.get("bcc", ""),
            "message_id": email_data.get("message_id", ""),
            "thread_id": email_data.get("thread_id", ""),
            "has_attachments": bool(email_data.get("attachments")),
            "attachment_count": len(email_data.get("attachments", [])),
        }
        
        # Create standardized document
        document = create_document(
            source="email",
            raw_text=raw_text,
            author=author,
            created_at=created_at,
            metadata=metadata
        )
        
        # Validate document
        is_valid, error = validate_document(document)
        if not is_valid:
            raise ValueError(f"Invalid document: {error}")
        
        return document
    
    def _extract_email_text(self, email_data: Dict[str, Any]) -> str:
        """
        Extract text content from email (prefer plain text, convert HTML if needed).
        
        Args:
            email_data: Email data dictionary
            
        Returns:
            Extracted text content
        """
        # Prefer plain text body
        body_text = email_data.get("body", "")
        body_html = email_data.get("body_html", "")
        body_html_alt = email_data.get("html", "")  # Alternative key name
        
        if body_text and body_text.strip():
            return body_text.strip()
        
        # Convert HTML to text if available
        html_content = body_html or body_html_alt
        if html_content and html_content.strip():
            try:
                text_content = self.html_converter.handle(html_content)
                return text_content.strip()
            except Exception as e:
                logger.warning(f"Failed to convert HTML to text: {str(e)}")
                # Return HTML as-is if conversion fails
                return html_content.strip()
        
        # Fallback: use subject if no body
        subject = email_data.get("subject", "")
        if subject:
            logger.warning("Email has no body content, using subject only")
            return f"Subject: {subject}"
        
        # Empty email
        logger.warning("Email has no extractable text content")
        return ""
    
    def _extract_author(self, email_data: Dict[str, Any]) -> str:
        """
        Extract author/sender from email data.
        
        Args:
            email_data: Email data dictionary
            
        Returns:
            Author string (email address or name)
        """
        from_field = email_data.get("from", "")
        if not from_field:
            return ""
        
        # Parse "Name <email@domain.com>" format
        name, email_addr = parseaddr(from_field)
        
        # Return name if available, otherwise email
        return name if name else email_addr
    
    def _extract_date(self, email_data: Dict[str, Any]) -> str:
        """
        Extract and normalize date from email data.
        
        Args:
            email_data: Email data dictionary
            
        Returns:
            ISO format date string
        """
        date_str = email_data.get("date", "")
        if not date_str:
            # Try alternative key names
            date_str = email_data.get("timestamp", "") or email_data.get("created_at", "")
        
        if not date_str:
            return ""
        
        try:
            # Try parsing RFC 2822 date format
            dt = parsedate_to_datetime(date_str)
            return dt.isoformat()
        except (ValueError, TypeError):
            try:
                # Try ISO format
                if isinstance(date_str, str):
                    dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    return dt.isoformat()
            except (ValueError, AttributeError):
                pass
        
        # If all parsing fails, return original string
        logger.warning(f"Could not parse email date: {date_str}")
        return date_str
