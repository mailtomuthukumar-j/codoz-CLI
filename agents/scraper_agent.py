"""
Scraper Agent — Async parallel web scraping.

Uses ThreadPoolExecutor to scrape multiple URLs concurrently.
Failed URLs update source quality scores in memory.
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

from .base_agent import BaseAgent


class ScraperAgent(BaseAgent):
    """
    Scraper Agent — Parallel web scraping with quality tracking.
    
    Scrapes multiple URLs concurrently using thread pool.
    Updates source quality in memory based on scrape success/failure.
    """

    def run(
        self,
        sources: list[str],
        domain: str,
        target_size: int,
        workers: int = 4
    ) -> list[dict]:
        """
        Scrape all sources concurrently.
        
        Args:
            sources: List of URLs to scrape
            domain: Domain being processed
            target_size: Target number of records
            workers: Number of parallel workers
            
        Returns:
            List of raw record dictionaries with text and source
        """
        return self.scrape(sources, domain, target_size, workers)

    def scrape(
        self,
        sources: list[str],
        domain: str,
        target_size: int,
        workers: int = 4
    ) -> list[dict]:
        """
        Scrape all sources using thread pool.
        
        Args:
            sources: List of URLs to scrape
            domain: Domain being processed
            target_size: Target number of records
            workers: Number of parallel workers
            
        Returns:
            List of raw record dictionaries
        """
        self.emit("agent:started", {"agent": "scraper", "domain": domain})
        self.log_step(f"Scraping {len(sources)} sources with {workers} workers...")
        
        raw_records = []
        failed_urls = []
        successful_urls = []
        
        def scrape_one(url: str) -> list[dict]:
            """Scrape a single URL with polite delay."""
            time.sleep(0.3)
            
            try:
                records = self.use_tool("web_scraper", url=url)
                return records, True, url
            except Exception as e:
                self.log_step(f"Scraper error for {url[:40]}: {e}", level="warning")
                return [], False, url
        
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(scrape_one, url): url for url in sources}
            
            completed = 0
            for future in as_completed(futures):
                records, success, url = future.result()
                
                if success:
                    raw_records.extend(records)
                    successful_urls.append(url)
                    if self.memory:
                        self.memory.update_source_stats(url, success=True)
                else:
                    failed_urls.append(url)
                    if self.memory:
                        self.memory.update_source_stats(url, success=False)
                
                completed += 1
                progress = int((completed / len(sources)) * 100)
                
                if completed % 2 == 0 or completed == len(sources):
                    self.log_step(
                        f"Progress: {completed}/{len(sources)} sources "
                        f"({len(raw_records)} records)"
                    )
        
        self.log_step(
            f"Scraping complete: {len(raw_records)} records from "
            f"{len(successful_urls)}/{len(sources)} sources "
            f"({len(failed_urls)} failed)"
        )
        
        self.emit("scrape:completed", {
            "domain": domain,
            "count": len(raw_records),
            "successful": len(successful_urls),
            "failed": len(failed_urls)
        })
        self.emit("agent:completed", {
            "agent": "scraper",
            "domain": domain,
            "records": len(raw_records)
        })
        
        if len(raw_records) < target_size * 0.5:
            self.log_step(
                f"Warning: Only {len(raw_records)} records (target: {target_size})",
                level="warning"
            )
        
        return raw_records

    def scrape_single(self, url: str) -> list[dict]:
        """
        Scrape a single URL (convenience method).
        
        Args:
            url: URL to scrape
            
        Returns:
            List of records from the URL
        """
        time.sleep(0.3)
        
        try:
            records = self.use_tool("web_scraper", url=url)
            if self.memory:
                self.memory.update_source_stats(url, success=True)
            return records
        except Exception as e:
            self.log_step(f"Failed to scrape {url}: {e}", level="warning")
            if self.memory:
                self.memory.update_source_stats(url, success=False)
            return []
