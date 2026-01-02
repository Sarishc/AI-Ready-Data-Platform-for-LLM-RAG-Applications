"""
Token Counting Utilities

Purpose:
    Count tokens in text for chunking and embedding operations.
    Supports multiple tokenization methods.
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Try to import tiktoken for accurate token counting
try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    logger.warning("tiktoken not available, using approximation for token counting")


class TokenCounter:
    """
    Counts tokens in text using various methods.
    
    Supports:
    - tiktoken (OpenAI tokenizer) - most accurate
    - Approximation (words * 1.3) - fallback
    """
    
    def __init__(self, model: str = "gpt-3.5-turbo"):
        """
        Initialize token counter.
        
        Args:
            model: Model name for tiktoken encoding (default: gpt-3.5-turbo)
        """
        self.model = model
        self.encoding = None
        
        if TIKTOKEN_AVAILABLE:
            try:
                self.encoding = tiktoken.encoding_for_model(model)
                logger.info(f"TokenCounter initialized with tiktoken (model: {model})")
            except Exception as e:
                logger.warning(f"Failed to load tiktoken encoding: {e}, using approximation")
                self.encoding = None
        else:
            logger.info("TokenCounter using approximation method")
    
    def count(self, text: str) -> int:
        """
        Count tokens in text.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Number of tokens
        """
        if self.encoding:
            return len(self.encoding.encode(text))
        else:
            return self._approximate_count(text)
    
    def _approximate_count(self, text: str) -> int:
        """
        Approximate token count using word-based estimation.
        
        Average: 1 token ≈ 0.75 words (or words * 1.33)
        This is a reasonable approximation for English text.
        
        Args:
            text: Text to count
            
        Returns:
            Approximate token count
        """
        if not text or not text.strip():
            return 0
        
        # Count words (split on whitespace and punctuation)
        words = re.findall(r'\b\w+\b', text)
        word_count = len(words)
        
        # Approximate: 1 token ≈ 0.75 words, so tokens ≈ words * 1.33
        # Round to nearest integer
        token_count = int(word_count * 1.33)
        
        # Ensure at least 1 token for non-empty text
        return max(1, token_count)
    
    def count_batch(self, texts: list) -> list:
        """
        Count tokens for multiple texts.
        
        Args:
            texts: List of texts to count
            
        Returns:
            List of token counts
        """
        return [self.count(text) for text in texts]


def get_token_counter(model: Optional[str] = None) -> TokenCounter:
    """
    Get a TokenCounter instance.
    
    Args:
        model: Optional model name for tiktoken
        
    Returns:
        TokenCounter instance
    """
    return TokenCounter(model=model or "gpt-3.5-turbo")

