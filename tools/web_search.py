"""
Web Search Tool — DuckDuckGo search using ddgs (or duckduckgo-search).

Provides autonomous web search capability for the Discovery Agent
to find data sources without hardcoded URLs.
"""

from typing import Optional
import time


def web_search(query: str, max_results: int = 10) -> list[dict]:
    """
    Search DuckDuckGo and return results.
    
    Args:
        query: Search query string
        max_results: Maximum number of results to return (default 10)
        
    Returns:
        List of result dictionaries with keys: title, href, body
    """
    DDGS = None
    
    try:
        from ddgs import DDGS as DDGS_new
        DDGS = DDGS_new
    except ImportError:
        pass
    
    if DDGS is None:
        try:
            from duckduckgo_search import DDGS as DDGS_old
            DDGS = DDGS_old
        except ImportError:
            print("[web_search] Neither 'ddgs' nor 'duckduckgo-search' is installed.")
            print("[web_search] Install with: pip install ddgs")
            return []
    
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        
        return [
            {
                "title": r.get("title", ""),
                "href": r.get("href", ""),
                "body": r.get("body", "")
            }
            for r in results
        ]
    
    except Exception as e:
        error_str = str(e).lower()
        
        if "rate" in error_str or "429" in error_str:
            print(f"[web_search] Rate limited, retrying in 5 seconds...")
            time.sleep(5)
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=max_results))
                return [
                    {
                        "title": r.get("title", ""),
                        "href": r.get("href", ""),
                        "body": r.get("body", "")
                    }
                    for r in results
                ]
            except Exception:
                print(f"[web_search] Search failed after retry: {e}")
                return []
        
        print(f"[web_search] Search failed: {e}")
        return []
