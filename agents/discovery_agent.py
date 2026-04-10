"""
Discovery Agent — Autonomously finds data sources for any domain.

Uses DuckDuckGo search to discover relevant open sources without
hardcoded URLs. Validates sources and stores quality scores in memory.
"""

import requests
from typing import Optional

from .base_agent import BaseAgent


class DiscoveryAgent(BaseAgent):
    """
    Discovery Agent — Finds data sources through web search.
    
    Does NOT rely on hardcoded URL lists. Queries DuckDuckGo to find
    relevant open sources, validates each URL, and stores quality
    scores in agent memory for future runs.
    """
    
    SEARCH_TEMPLATES = [
        "{domain} facts and information site:.gov OR site:.edu OR site:.org",
        "{domain} research articles open access",
        "{domain} knowledge base comprehensive guide",
        "{domain} terminology definitions explained",
        "learn about {domain} complete overview",
        "{domain} database resources official",
        "{domain} reference materials authoritative",
    ]

    def run(self, domain: str, count_needed: int) -> list[str]:
        """
        Find valid data sources for a domain.
        
        Args:
            domain: Domain to find sources for
            count_needed: Minimum number of sources needed
            
        Returns:
            List of valid URL strings
        """
        return self.discover(domain, count_needed)

    def discover(self, domain: str, count_needed: int) -> list[str]:
        """
        Discover and validate sources for a domain.
        
        Args:
            domain: Domain to find sources for
            count_needed: Minimum number of sources needed
            
        Returns:
            List of validated URLs
        """
        self.emit("agent:started", {"agent": "discovery", "domain": domain})
        
        cached = []
        if self.memory:
            cached = self.memory.get_sources(domain)
        
        valid_urls = [s["url"] for s in cached if s.get("fail_count", 0) < 3]
        
        self.log_step(f"Found {len(valid_urls)} cached sources (need {count_needed})")
        
        if len(valid_urls) >= count_needed:
            self.log_step(f"Using {count_needed} cached sources")
            return valid_urls[:count_needed]
        
        discovered = set(valid_urls)
        
        for template in self.SEARCH_TEMPLATES:
            if len(discovered) >= count_needed * 2:
                break
            
            query = template.format(domain=domain)
            self.log_step(f"Searching: {query[:60]}...")
            
            results = self.use_tool("web_search", query=query, max_results=10)
            
            for r in results:
                url = r.get("href") or r.get("url", "")
                if url and url.startswith("http") and url not in discovered:
                    discovered.add(url)
        
        self.log_step(f"Discovered {len(discovered)} total URLs, validating...")
        
        validated = []
        for url in list(discovered)[:count_needed * 3]:
            if len(validated) >= count_needed:
                break
            
            if self._validate_url(url):
                validated.append(url)
                if self.memory:
                    self.memory.add_source(url, domain)
                self.log_step(f"Valid source: {url[:60]}...")
            else:
                if self.memory:
                    self.memory.update_source_stats(url, success=False)
        
        self.log_step(f"Validated {len(validated)}/{len(discovered)} sources")
        self.emit("source:discovered", {"domain": domain, "count": len(validated)})
        self.emit("agent:completed", {"agent": "discovery", "domain": domain, "sources": len(validated)})
        
        return validated

    def _validate_url(self, url: str) -> bool:
        """
        Check if URL is accessible and not login-gated.
        
        Args:
            url: URL to validate
            
        Returns:
            True if URL is valid and accessible
        """
        LOGIN_SIGNALS = ["login", "signin", "subscribe", "paywall", "register", "account"]
        
        try:
            response = requests.head(
                url,
                timeout=5,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; CodozBot/1.0)"
                },
                allow_redirects=True
            )
            
            if response.status_code >= 400:
                return False
            
            final_url = response.url.lower()
            
            for signal in LOGIN_SIGNALS:
                if signal in final_url:
                    return False
            
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type and content_type != "":
                return False
            
            return True
            
        except requests.RequestException:
            return False
        except Exception:
            return False

    def search_alternative_queries(self, domain: str, base_results: int = 0) -> list[dict]:
        """
        Search with alternative query patterns when initial search is sparse.
        
        Args:
            domain: Domain to search
            base_results: Current number of results to add
            
        Returns:
            List of search result dictionaries
        """
        alt_templates = [
            f"{domain} wiki",
            f"{domain} glossary",
            f"{domain} examples tutorial",
            f"{domain} overview summary",
            f"what is {domain}",
            f"about {domain} explained",
        ]
        
        all_results = []
        
        for query in alt_templates:
            if len(all_results) >= base_results * 2:
                break
            
            results = self.use_tool("web_search", query=query, max_results=10)
            all_results.extend(results)
        
        seen = set()
        unique = []
        for r in all_results:
            url = r.get("href", "")
            if url and url not in seen:
                seen.add(url)
                unique.append(r)
        
        return unique
