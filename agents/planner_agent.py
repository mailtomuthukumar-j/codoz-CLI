"""
Planner Agent — Builds execution plans for dataset generation.

Analyzes the configuration and domain to create a complete execution
plan determining which agents to run, how many sources to discover,
and what parallelization strategies to use.
"""

import math
from typing import Optional

from .base_agent import BaseAgent


class PlannerAgent(BaseAgent):
    """
    Planner Agent — Analyzes configuration and produces execution plans.
    
    The planner is the first agent to run in any pipeline. It examines:
    - Target domain and size requirements
    - Cached sources from previous runs
    - Available agents and resources
    
    Produces an ExecutionPlan dict that guides the rest of the pipeline.
    """
    
    def run(self, domain: str, config: dict) -> dict:
        """
        Build a complete execution plan for one domain job.
        
        Args:
            domain: Domain to plan for
            config: Full job configuration
            
        Returns:
            ExecutionPlan dict with agents, sources, and strategies
        """
        return self.plan(domain, config)

    def plan(self, domain: str, config: dict) -> dict:
        """
        Analyze config and create execution plan.
        
        Args:
            domain: Domain to plan for
            config: Full configuration dictionary
            
        Returns:
            ExecutionPlan with agents, sources_needed, and strategies
        """
        cached = []
        if self.memory:
            cached = self.memory.get_sources(domain)
        
        sources_needed = self._calculate_sources_needed(config)
        
        run_discovery = len(cached) < sources_needed
        
        scraper_workers = self._calculate_workers(sources_needed)
        
        agents_to_run = self._determine_agents(run_discovery)
        
        estimated_records = sources_needed * 50
        
        strategy = "cached+discovery" if cached else "full_discovery"
        if len(cached) >= sources_needed:
            strategy = "cached_only"
        
        self.log_step(f"Plan: {sources_needed} sources, {len(agents_to_run)} agents, strategy={strategy}")
        
        return {
            "job_id": self.job_id,
            "domain": domain,
            "target_size": config.get("size", 500),
            "sources_needed": sources_needed,
            "cached_sources": len(cached),
            "run_discovery": run_discovery,
            "parallel_scraping": True,
            "scraper_workers": scraper_workers,
            "agents": agents_to_run,
            "estimated_raw_records": estimated_records,
            "strategy": strategy,
            "format": config.get("format", "JSON"),
            "include_sources": config.get("includeSources", False),
            "vector_store": config.get("vectorStore", False)
        }

    def _calculate_sources_needed(self, config: dict) -> int:
        """
        Calculate how many sources are needed based on target size.
        
        Formula: size * 5 raw records needed; avg 50 records/source
        
        Args:
            config: Configuration dictionary
            
        Returns:
            Minimum number of sources needed
        """
        target_size = config.get("size", 500)
        raw_needed = target_size * 5
        records_per_source = 50
        
        sources = max(5, math.ceil(raw_needed / records_per_source))
        
        return sources

    def _calculate_workers(self, sources_needed: int) -> int:
        """
        Calculate optimal number of scraper workers.
        
        Args:
            sources_needed: Number of sources to scrape
            
        Returns:
            Optimal worker count (1-4)
        """
        return min(4, max(1, sources_needed // 3))

    def _determine_agents(self, run_discovery: bool) -> list:
        """
        Determine which agents to run in order.
        
        Args:
            run_discovery: Whether discovery agent should run
            
        Returns:
            List of agent names in execution order
        """
        agents = []
        
        if run_discovery:
            agents.append("discovery")
        
        agents.extend([
            "scraper",
            "cleaner",
            "classifier",
            "validator",
            "packager"
        ])
        
        return agents
