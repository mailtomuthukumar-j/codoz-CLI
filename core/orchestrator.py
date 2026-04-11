"""
Orchestrator — Minimal pipeline execution for CODOZ.
"""

import argparse
import json
import sys
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.job_queue import JobQueue
from core.agent_memory import AgentMemory
from core.tool_registry import get_tool_registry
from core.event_bus import get_event_bus

from agents.planner_agent import PlannerAgent
from agents.discovery_agent import DiscoveryAgent
from agents.scraper_agent import ScraperAgent
from agents.cleaner_agent import CleanerAgent
from agents.rewriter_agent import RewriterAgent
from agents.classifier_agent import ClassifierAgent
from agents.validator_agent import ValidatorAgent
from agents.packager_agent import PackagerAgent


class Orchestrator:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.job_id = self.config.get("jobId", "unknown")
        
        self.registry = get_tool_registry()
        self.memory = AgentMemory()
        self.bus = get_event_bus()
        self.queue = JobQueue()

    def _load_config(self) -> dict:
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config not found: {self.config_path}")
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def run(self) -> dict:
        domains = self.config.get("domains", [])
        parallel = self.config.get("parallel", False)
        max_workers = self.config.get("maxParallelJobs", 3)
        
        results = {}
        
        if parallel:
            results = self._run_parallel(domains, max_workers)
        else:
            results = self._run_sequential(domains)
        
        return results

    def _run_sequential(self, domains: list) -> dict:
        results = {}
        for domain in domains:
            try:
                result = self._run_domain_pipeline(domain)
                results[domain] = result
            except Exception as e:
                results[domain] = {"error": str(e)}
        return results

    def _run_parallel(self, domains: list, max_workers: int) -> dict:
        results = {}
        def run_single(domain):
            return domain, self._run_domain_pipeline(domain)
        
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(run_single, domain): domain for domain in domains}
            for future in as_completed(futures):
                domain = futures[future]
                try:
                    domain_name, result = future.result()
                    results[domain_name] = result
                except Exception as e:
                    results[domain] = {"error": str(e)}
        return results

    def _run_domain_pipeline(self, domain: str) -> dict:
        job_id = f"{self.job_id}_{domain}"
        self.queue.create_job(job_id, domain, {**self.config, "domain": domain})
        
        plan = self._run_planner(domain)
        
        sources = []
        if plan.get("run_discovery", True):
            sources = self._run_discovery(domain, plan["sources_needed"])
        else:
            cached = self.memory.get_sources(domain)[:plan["sources_needed"]]
            sources = [s["url"] for s in cached]
        
        if not sources:
            raise RuntimeError(f"No sources found for domain: {domain}")
        
        raw_data = self._run_scraper(sources, domain, plan)
        if not raw_data:
            raise RuntimeError(f"No data scraped for domain: {domain}")
        
        clean_data = self._run_cleaner(raw_data)
        if not clean_data:
            raise RuntimeError(f"No clean data for domain: {domain}")
        
        rewritten_data = self._run_rewriter(clean_data, domain)
        
        classified_data = self._run_classifier(rewritten_data, domain)
        validated = self._run_validator(classified_data, domain, plan["target_size"])
        packager_result = self._run_packager(validated, domain, job_id)
        
        output_path = packager_result.get("output_path", "")
        records_count = packager_result.get("records", len(classified_data))
        
        self.queue.update_job(
            job_id,
            status="done",
            progress=100,
            result_path=output_path,
            quality_score=validated["score"]
        )
        
        return {
            "domain": domain,
            "records": records_count,
            "quality_score": validated["score"],
            "output_path": output_path,
            "sources": len(sources)
        }

    def _run_planner(self, domain: str) -> dict:
        agent = PlannerAgent(
            name="planner", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(domain, self.config)

    def _run_discovery(self, domain: str, count_needed: int) -> list:
        agent = DiscoveryAgent(
            name="discovery", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(domain, count_needed)

    def _run_scraper(self, sources: list, domain: str, plan: dict) -> list:
        workers = plan.get("scraper_workers", 4)
        target_size = plan.get("target_size", 500)
        agent = ScraperAgent(
            name="scraper", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(sources, domain, target_size, workers)

    def _run_cleaner(self, raw_data: list) -> list:
        agent = CleanerAgent(
            name="cleaner", domain="",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(raw_data)

    def _run_classifier(self, clean_data: list, domain: str) -> list:
        agent = ClassifierAgent(
            name="classifier", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(clean_data, domain)

    def _run_rewriter(self, clean_data: list, domain: str) -> list:
        agent = RewriterAgent(
            name="rewriter", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(clean_data, domain)

    def _run_validator(self, classified_data: list, domain: str, target_size: int) -> dict:
        agent = ValidatorAgent(
            name="validator", domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(classified_data, domain, target_size)

    def _run_packager(self, validated: dict, domain: str, job_id: str) -> dict:
        agent = PackagerAgent(
            name="packager", domain=domain,
            job_id=job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(validated, self.config, job_id, domain)


def main():
    parser = argparse.ArgumentParser(description="CODOZ Orchestrator")
    parser.add_argument("--config", required=True, help="Path to config")
    args = parser.parse_args()
    
    try:
        orchestrator = Orchestrator(args.config)
        orchestrator.run()
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
