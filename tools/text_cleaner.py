"""
Text Cleaner Tool — Text cleaning and normalization utilities.

Provides various text cleaning operations including HTML stripping,
unicode normalization, whitespace collapsing, and boilerplate removal.
"""

import re
import unicodedata


def text_cleaner(text: str, operation: str = "full_clean") -> str:
    """
    Apply cleaning operations to text.
    
    Args:
        text: Input text to clean
        operation: Operation to perform:
            - "full_clean": Complete cleaning pipeline (default)
            - "strip_html": Remove HTML tags only
            - "normalize": Normalize whitespace and unicode only
            - "remove_urls": Remove inline URLs only
            
    Returns:
        Cleaned text string
    """
    if not text:
        return ""
    
    if operation == "full_clean":
        text = _strip_html(text)
        text = _normalize_unicode(text)
        text = _collapse_whitespace(text)
        text = _smart_quotes_to_straight(text)
        text = _remove_non_printable(text)
        text = _remove_urls(text)
        text = _remove_email_addresses(text)
        text = _clean_special_chars(text)
    
    elif operation == "strip_html":
        text = _strip_html(text)
    
    elif operation == "normalize":
        text = _normalize_unicode(text)
        text = _collapse_whitespace(text)
    
    elif operation == "remove_urls":
        text = _remove_urls(text)
    
    return text.strip()


def _strip_html(text: str) -> str:
    """Remove HTML tags from text."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(text, "html.parser")
        return soup.get_text(separator=" ", strip=True)
    except ImportError:
        text = re.sub(r'<[^>]+>', ' ', text)
        return re.sub(r'\s+', ' ', text).strip()


def _normalize_unicode(text: str) -> str:
    """Normalize unicode characters to NFKD form."""
    return unicodedata.normalize("NFKD", text)


def _collapse_whitespace(text: str) -> str:
    """Collapse multiple whitespace characters into single spaces."""
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    return text.strip()


def _smart_quotes_to_straight(text: str) -> str:
    """Convert smart/curly quotes to straight quotes."""
    replacements = {
        '\u2018': "'",
        '\u2019': "'",
        '\u201a': "'",
        '\u201b': "'",
        '\u201c': '"',
        '\u201d': '"',
        '\u201e': '"',
        '\u201f': '"',
        '\u2010': '-',
        '\u2011': '-',
        '\u2012': '-',
        '\u2013': '-',
        '\u2014': '-',
        '\u2015': '-',
    }
    
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    return text


def _remove_non_printable(text: str) -> str:
    """Remove non-printable characters."""
    return ''.join(c for c in text if c.isprintable() or c in '\n\r\t')


def _remove_urls(text: str) -> str:
    """Remove inline URLs from text."""
    url_pattern = r'https?://\S+|www\.\S+|ftp://\S+'
    text = re.sub(url_pattern, '', text)
    return text


def _remove_email_addresses(text: str) -> str:
    """Remove email addresses from text."""
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    return re.sub(email_pattern, '', text)


def _clean_special_chars(text: str) -> str:
    """Clean up special characters and encodings."""
    text = text.replace('\xa0', ' ')
    text = text.replace('\u200b', '')
    text = text.replace('\u200c', '')
    text = text.replace('\u200d', '')
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
    return text


def extract_sentences(text: str) -> list[str]:
    """
    Split text into sentences.
    
    Args:
        text: Input text
        
    Returns:
        List of sentences
    """
    sentence_endings = r'[.!?]+[\s\n]+'
    sentences = re.split(sentence_endings, text)
    return [s.strip() for s in sentences if s.strip()]


def truncate_text(text: str, max_length: int = 1000, suffix: str = "...") -> str:
    """
    Truncate text to maximum length.
    
    Args:
        text: Input text
        max_length: Maximum length
        suffix: Suffix to add when truncated
        
    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    
    truncated = text[:max_length - len(suffix)]
    last_space = truncated.rfind(' ')
    
    if last_space > max_length * 0.7:
        truncated = truncated[:last_space]
    
    return truncated + suffix
