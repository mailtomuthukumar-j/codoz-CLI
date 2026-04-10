"""
Web Scraper Tool — HTTP fetching and HTML parsing.

Uses requests and BeautifulSoup to scrape web pages and extract
structured text content from various HTML elements.
"""

import requests
from typing import Optional


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CodozBot/1.0; +https://codoz.ai)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9"
}


def web_scraper(url: str, timeout: int = 12) -> list[dict]:
    """
    Scrape a URL and extract structured text records.
    
    Args:
        url: URL to scrape
        timeout: Request timeout in seconds (default 12)
        
    Returns:
        List of record dictionaries with keys: text, source
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"[web_scraper] Failed to fetch {url}: {e}")
        return []
    
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("[web_scraper] beautifulsoup4 not installed")
        return []
    
    try:
        soup = BeautifulSoup(response.text, "html.parser")
        
        for tag in soup(["nav", "footer", "header", "script", "style",
                         "aside", "form", "button", "iframe", "noscript",
                         "svg", "path", "meta", "link"]):
            tag.decompose()
        
        records = []
        
        for element in soup.find_all(["p", "article", "section", "li", 
                                       "blockquote", "div", "span", "td"]):
            text = element.get_text(separator=" ", strip=True)
            
            if len(text) > 40 and not _is_navigation(text):
                records.append({"text": text, "source": url})
        
        if not records:
            main_content = soup.find("main") or soup.find("body")
            if main_content:
                text = main_content.get_text(separator=" ", strip=True)
                if len(text) > 40:
                    records.append({"text": text, "source": url})
        
        return records
    
    except Exception as e:
        print(f"[web_scraper] Failed to parse {url}: {e}")
        return []


def _is_navigation(text: str) -> bool:
    """
    Check if text appears to be navigation/boilerplate.
    
    Args:
        text: Text to check
        
    Returns:
        True if text appears to be navigation
    """
    nav_signals = [
        "cookie", "privacy", "terms", "conditions", "copyright",
        "subscribe", "newsletter", "sign up", "log in", "login",
        "register", "all rights reserved", "contact us", "about us"
    ]
    
    text_lower = text.lower()
    
    for signal in nav_signals:
        if signal in text_lower and len(text) < 200:
            return True
    
    return False
