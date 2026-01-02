"""
Text Cleaning and Normalization

Purpose:
    Cleans and normalizes raw text extracted from various sources.

Responsibilities:
    - Remove noise (extra whitespace, special characters, artifacts)
    - Normalize encoding (UTF-8 standardization)
    - Remove or handle HTML/XML tags
    - Normalize whitespace and line breaks
    - Remove headers, footers, and signatures
    - Handle language-specific cleaning
    - Remove sensitive information (PII, if configured)
    - Preserve document structure markers
"""

import re
import logging
import unicodedata
from typing import Dict, Optional, Any, List
from html import unescape

logger = logging.getLogger(__name__)


class TextCleaner:
    """
    Cleans and normalizes text content.
    
    Applies various cleaning strategies based on configuration.
    Ensures consistent text format for downstream processing.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize text cleaner with configuration.
        
        Args:
            config: Configuration dictionary with cleaning rules.
                   Expected structure:
                   {
                       "processing": {
                           "cleaning": {
                               "remove_extra_whitespace": bool,
                               "normalize_unicode": bool,
                               "remove_html_tags": bool,
                               "remove_special_characters": bool,
                               "remove_pii": bool,
                               "pii_types": list
                           }
                       }
                   }
        """
        cleaning_config = config.get("processing", {}).get("cleaning", {})
        
        self.remove_extra_whitespace = cleaning_config.get("remove_extra_whitespace", True)
        self.normalize_unicode = cleaning_config.get("normalize_unicode", True)
        self.remove_html_tags = cleaning_config.get("remove_html_tags", True)
        self.remove_special_characters = cleaning_config.get("remove_special_characters", False)
        self.remove_pii = cleaning_config.get("remove_pii", False)
        self.pii_types = cleaning_config.get("pii_types", [])
        
        # Common patterns for headers, footers, and signatures
        self.header_patterns = [
            r'^Page\s+\d+.*$',  # Page numbers
            r'^Confidential.*$',  # Confidential headers
            r'^DRAFT.*$',  # Draft headers
        ]
        
        self.footer_patterns = [
            r'^Page\s+\d+\s+of\s+\d+.*$',  # Page X of Y
            r'^.*\d{1,2}/\d{1,2}/\d{4}.*$',  # Dates in footer
        ]
        
        # Email signature patterns
        self.signature_patterns = [
            r'(?i)^\s*--\s*$',  # Standard signature separator
            r'(?i)^\s*Best regards,?\s*$',
            r'(?i)^\s*Sincerely,?\s*$',
            r'(?i)^\s*Sent from.*$',
            r'(?i)^\s*This email.*confidential.*$',
        ]
        
        logger.info(f"TextCleaner initialized: remove_whitespace={self.remove_extra_whitespace}, "
                   f"remove_html={self.remove_html_tags}, remove_pii={self.remove_pii}")
    
    def clean(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Clean and normalize text content.
        
        Args:
            text: Raw text to clean
            metadata: Optional document metadata
            
        Returns:
            Dictionary with:
            - cleaned_text: Cleaned text content
            - cleaning_metadata: Information about what was cleaned
        """
        if not text:
            return {
                "cleaned_text": "",
                "cleaning_metadata": {"original_length": 0, "cleaned_length": 0}
            }
        
        original_length = len(text)
        cleaned = text
        
        cleaning_metadata = {
            "original_length": original_length,
            "steps_applied": []
        }
        
        # Step 1: Remove HTML/XML tags
        if self.remove_html_tags:
            cleaned = self._remove_html_tags(cleaned)
            cleaning_metadata["steps_applied"].append("remove_html_tags")
        
        # Step 2: Normalize unicode
        if self.normalize_unicode:
            cleaned = self._normalize_unicode(cleaned)
            cleaning_metadata["steps_applied"].append("normalize_unicode")
        
        # Step 3: Remove headers and footers
        cleaned = self._remove_headers_footers(cleaned)
        cleaning_metadata["steps_applied"].append("remove_headers_footers")
        
        # Step 4: Remove signatures (especially for emails)
        if metadata and metadata.get("source") == "email":
            cleaned = self._remove_signatures(cleaned)
            cleaning_metadata["steps_applied"].append("remove_signatures")
        
        # Step 5: Remove extra whitespace
        if self.remove_extra_whitespace:
            cleaned = self._remove_extra_whitespace(cleaned)
            cleaning_metadata["steps_applied"].append("remove_extra_whitespace")
        
        # Step 6: Remove special characters (if configured)
        if self.remove_special_characters:
            cleaned = self._remove_special_characters(cleaned)
            cleaning_metadata["steps_applied"].append("remove_special_characters")
        
        # Step 7: Remove PII (if configured)
        if self.remove_pii:
            cleaned, pii_removed = self._remove_pii_internal(cleaned)
            cleaning_metadata["steps_applied"].append("remove_pii")
            cleaning_metadata["pii_removed"] = pii_removed
        
        cleaning_metadata["cleaned_length"] = len(cleaned)
        cleaning_metadata["reduction_percent"] = (
            (original_length - len(cleaned)) / original_length * 100
            if original_length > 0 else 0
        )
        
        return {
            "cleaned_text": cleaned,
            "cleaning_metadata": cleaning_metadata
        }
    
    def _remove_html_tags(self, text: str) -> str:
        """Remove HTML/XML tags from text."""
        # First unescape HTML entities
        text = unescape(text)
        
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        return text
    
    def _normalize_unicode(self, text: str) -> str:
        """Normalize unicode characters."""
        # Normalize to NFC (Canonical Decomposition, followed by Canonical Composition)
        text = unicodedata.normalize('NFC', text)
        
        # Replace common unicode whitespace with regular space
        text = text.replace('\u2009', ' ')  # Thin space
        text = text.replace('\u2008', ' ')  # Punctuation space
        text = text.replace('\u2007', ' ')  # Figure space
        text = text.replace('\u2006', ' ')  # Six-per-em space
        text = text.replace('\u2005', ' ')  # Four-per-em space
        text = text.replace('\u2004', ' ')  # Three-per-em space
        text = text.replace('\u2003', ' ')  # Em space
        text = text.replace('\u2002', ' ')  # En space
        text = text.replace('\u2000', ' ')  # En quad
        text = text.replace('\u2001', ' ')  # Em quad
        text = text.replace('\u00A0', ' ')  # Non-breaking space
        
        return text
    
    def _remove_headers_footers(self, text: str) -> str:
        """Remove common header and footer patterns."""
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            
            # Check if line matches header patterns
            is_header = any(re.match(pattern, line_stripped, re.IGNORECASE) 
                          for pattern in self.header_patterns)
            
            # Check if line matches footer patterns
            is_footer = any(re.match(pattern, line_stripped, re.IGNORECASE) 
                          for pattern in self.footer_patterns)
            
            if not (is_header or is_footer):
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _remove_signatures(self, text: str) -> str:
        """Remove email signatures and closing phrases."""
        lines = text.split('\n')
        cleaned_lines = []
        signature_started = False
        
        for line in lines:
            line_stripped = line.strip()
            
            # Check if this line indicates signature start
            if any(re.match(pattern, line_stripped) for pattern in self.signature_patterns):
                signature_started = True
                continue
            
            # If signature started, check for continuation
            if signature_started:
                # Stop if we hit a blank line after signature markers
                if not line_stripped:
                    break
                # Continue collecting signature lines (email addresses, phone numbers, etc.)
                if re.match(r'^[\w\.-]+@[\w\.-]+\.\w+', line_stripped):  # Email pattern
                    continue
                if re.match(r'^\+?[\d\s\-\(\)]+$', line_stripped):  # Phone pattern
                    continue
                # If we hit substantial content again, stop signature removal
                if len(line_stripped) > 20:
                    signature_started = False
                    cleaned_lines.append(line)
            else:
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _remove_extra_whitespace(self, text: str) -> str:
        """Remove extra whitespace while preserving structure."""
        # Replace multiple spaces with single space
        text = re.sub(r' +', ' ', text)
        
        # Replace multiple newlines (3+) with double newline (paragraph break)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Remove trailing whitespace from each line
        lines = [line.rstrip() for line in text.split('\n')]
        text = '\n'.join(lines)
        
        # Remove leading/trailing whitespace from entire text
        text = text.strip()
        
        return text
    
    def _remove_special_characters(self, text: str) -> str:
        """Remove special characters while preserving alphanumeric and basic punctuation."""
        # Keep alphanumeric, spaces, and basic punctuation
        text = re.sub(r'[^\w\s\.\,\!\?\;\:\-\(\)\[\]\"\']', '', text)
        return text
    
    def remove_pii(self, text: str) -> tuple:
        """
        Remove or mask personally identifiable information.
        
        Public method that can be called directly.
        
        Args:
            text: Text potentially containing PII
            
        Returns:
            Tuple of (cleaned_text, pii_removed_list)
        """
        return self._remove_pii_internal(text)
    
    def _remove_pii_internal(self, text: str) -> tuple:
        """
        Internal method to remove or mask personally identifiable information.
        
        Args:
            text: Text potentially containing PII
            
        Returns:
            Tuple of (cleaned_text, pii_removed_list)
        """
        pii_removed = []
        cleaned = text
        
        # Email addresses
        if "email" in self.pii_types:
            email_pattern = r'\b[\w\.-]+@[\w\.-]+\.\w+\b'
            emails = re.findall(email_pattern, cleaned)
            if emails:
                pii_removed.extend([("email", email) for email in emails])
                cleaned = re.sub(email_pattern, '[EMAIL]', cleaned)
        
        # Phone numbers (US format)
        if "phone" in self.pii_types:
            phone_pattern = r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
            phones = re.findall(phone_pattern, cleaned)
            if phones:
                pii_removed.extend([("phone", phone) for phone in phones])
                cleaned = re.sub(phone_pattern, '[PHONE]', cleaned)
        
        # SSN (US format)
        if "ssn" in self.pii_types:
            ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
            ssns = re.findall(ssn_pattern, cleaned)
            if ssns:
                pii_removed.extend([("ssn", ssn) for ssn in ssns])
                cleaned = re.sub(ssn_pattern, '[SSN]', cleaned)
        
        return cleaned, pii_removed
