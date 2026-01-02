"""
Ingestion Utilities

Helper functions for the ingestion module.
"""

import logging
import os
from typing import Optional


def setup_logging(config: dict) -> None:
    """
    Set up logging configuration for ingestion module.
    
    Args:
        config: Configuration dictionary with logging settings
    """
    log_config = config.get("logging", {})
    log_level = log_config.get("level", "INFO")
    log_format = log_config.get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    log_file = log_config.get("file_path", "./logs/platform.log")
    
    # Create logs directory if it doesn't exist
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=log_format,
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )


def safe_read_file(file_path: str, encoding: str = "utf-8") -> Optional[str]:
    """
    Safely read a file with error handling.
    
    Args:
        file_path: Path to file
        encoding: File encoding (default: utf-8)
        
    Returns:
        File contents as string, or None if read fails
    """
    try:
        with open(file_path, 'r', encoding=encoding) as f:
            return f.read()
    except Exception as e:
        logging.error(f"Failed to read file {file_path}: {str(e)}")
        return None

