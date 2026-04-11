"""
Orchestrator — Production-grade intent-aware pipeline for CODOZ v3.0

Pipeline (Phase 3 - 10 agents):
1. Intent Analyzer Agent → Domain refinement, auto intelligence
2. Planner Agent → Execution strategy
3. Discovery Agent → Source finding
4. Scraper Agent → Data collection
5. Cleaner Agent → Noise removal
6. Rewriter Agent → Content structuring
7. Classifier Agent → Content categorization
8. Validator Agent → Quality scoring (threshold 70+)
9. Content Filter Agent → Strict filtering (forums, ads, rejected)
10. Storage Agent → Nested folder output

Phase 4: Auto Domain Intelligence
- Hidden intent detection
- Domain override logic
- Taxonomy normalization

Phase 6: Production Rules
- Strict content filtering before save
- No forums, ads, or community content
- Only validated, high-quality records
"""

import argparse
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.job_queue import JobQueue
from core.agent_memory import AgentMemory
from core.tool_registry import get_tool_registry
from core.event_bus import get_event_bus

from agents.intent_analyzer_agent import IntentAnalyzerAgent
from agents.planner_agent import PlannerAgent
from agents.discovery_agent import DiscoveryAgent
from agents.scraper_agent import ScraperAgent
from agents.cleaner_agent import CleanerAgent
from agents.rewriter_agent import RewriterAgent
from agents.classifier_agent import ClassifierAgent
from agents.validator_agent import ValidatorAgent
from agents.content_filter_agent import ContentFilterAgent
from agents.quality_scorer_agent import QualityScorerAgent
from agents.correction_agent import CorrectionAgent
from agents.training_formatter_agent import TrainingFormatterAgent
from agents.storage_agent import StorageAgent


class Orchestrator:
    """
    Production-grade orchestrator with strict filtering and nested storage.
    """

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
        self.queue.update_job(job_id, status="running")
        
        intent_result = self._run_intent_analysis(domain)
        self.queue.update_job(job_id, progress=10, agent_state={"intent_analyzer": "completed"})
        
        plan = self._run_planner(intent_result)
        self.queue.update_job(job_id, progress=15, agent_state={"planner": "completed"})
        
        sources = []
        if plan.get("run_discovery", True):
            sources = self._run_discovery(intent_result, plan["sources_needed"])
        else:
            cached = self.memory.get_sources(domain)[:plan["sources_needed"]]
            sources = [s["url"] for s in cached]
        
        if not sources:
            raise RuntimeError(f"No sources found for domain: {domain}")
        
        raw_data = self._run_scraper(sources, domain, plan)
        if not raw_data:
            raise RuntimeError(f"No data scraped for domain: {domain}")
        self.queue.update_job(job_id, progress=40, agent_state={"scraper": "completed"})
        
        clean_data = self._run_cleaner(raw_data)
        if not clean_data:
            raise RuntimeError(f"No clean data for domain: {domain}")
        self.queue.update_job(job_id, progress=50, agent_state={"cleaner": "completed"})
        
        rewritten_data = self._run_rewriter(clean_data, intent_result)
        self.queue.update_job(job_id, progress=60, agent_state={"rewriter": "completed"})
        
        classified_data = self._run_classifier(rewritten_data, intent_result)
        self.queue.update_job(job_id, progress=70, agent_state={"classifier": "completed"})
        
        validated = self._run_validator(classified_data, domain, plan["target_size"])
        self.queue.update_job(job_id, progress=70, agent_state={"validator": "completed"})
        
        quality_result = self._run_quality_scorer(validated["records"], intent_result)
        self.queue.update_job(job_id, progress=80, agent_state={"quality_scorer": "completed"})
        
        correction_result = self._run_correction(quality_result["records"], intent_result)
        self.queue.update_job(job_id, progress=85, agent_state={"correction": "completed"})
        
        filtered = self._run_content_filter(correction_result, intent_result)
        self.queue.update_job(job_id, progress=90, agent_state={"content_filter": "completed"})
        
        storage_result = self._run_storage(filtered, domain, job_id, intent_result)
        
        self.queue.update_job(
            job_id,
            status="done",
            progress=100,
            result_path=storage_result.get("output_path", ""),
            quality_score=quality_result["avg_quality"]
        )
        
        return {
            "domain": domain,
            "intent": intent_result,
            "records": storage_result.get("records", len(filtered)),
            "quality_score": quality_result["avg_quality"],
            "output_path": storage_result.get("output_path", ""),
            "output_paths": storage_result.get("output_paths", []),
            "sources": len(sources),
            "quality_summary": quality_result["summary"],
            "filter_stats": storage_result.get("filter_stats", {})
        }

    def _run_intent_analysis(self, domain: str) -> dict:
        agent = IntentAnalyzerAgent(
            name="intent_analyzer",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.analyze(domain)

    def _run_planner(self, intent_result: dict) -> dict:
        agent = PlannerAgent(
            name="planner",
            domain=intent_result.get("refined_domain", intent_result.get("primary_domain", "general")) or "general",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(
            intent_result.get("intent", intent_result.get("primary_domain", "general")),
            self.config
        )

    def _run_discovery(self, intent_result: dict, count_needed: int) -> list:
        agent = DiscoveryAgent(
            name="discovery",
            domain=intent_result.get("refined_domain", intent_result.get("primary_domain", "general")) or "general",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        search_term = intent_result.get("search_terms", [intent_result.get("primary_domain", "general")])[0]
        return agent.run(search_term, count_needed)

    def _run_scraper(self, sources: list, domain: str, plan: dict) -> list:
        workers = plan.get("scraper_workers", 4)
        target_size = plan.get("target_size", 500)
        agent = ScraperAgent(
            name="scraper",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(sources, domain, target_size, workers)

    def _run_cleaner(self, raw_data: list) -> list:
        agent = CleanerAgent(
            name="cleaner",
            domain="",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(raw_data)

    def _run_rewriter(self, clean_data: list, intent_result: dict) -> list:
        agent = RewriterAgent(
            name="rewriter",
            domain=intent_result.get("primary_domain", "") or "",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(clean_data, intent_result.get("primary_domain", "") or "")

    def _run_classifier(self, clean_data: list, intent_result: dict) -> list:
        agent = ClassifierAgent(
            name="classifier",
            domain=intent_result.get("primary_domain", "") or "",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(clean_data, intent_result.get("primary_domain", "") or "")

    def _run_validator(self, classified_data: list, domain: str, target_size: int) -> dict:
        agent = ValidatorAgent(
            name="validator",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.run(classified_data, domain, target_size)

    def _run_quality_scorer(self, records: list, intent_result: dict) -> dict:
        agent = QualityScorerAgent(
            name="quality_scorer",
            domain=intent_result.get("primary_domain", ""),
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        return agent.score(records, intent_result)

    def _run_correction(self, records: list, intent_result: dict) -> list:
        agent = CorrectionAgent(
            name="correction",
            domain=intent_result.get("primary_domain", ""),
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        result = agent.correct(records, intent_result.get("intent", intent_result.get("sub_domain", "")))

        corrected = []
        for i, record in enumerate(records):
            correction = result["results"][i]
            record["correction_status"] = correction["status"]
            record["correction_reason"] = correction["reason"]
            if correction["fixed_content"]:
                record["content"] = correction["fixed_content"]
            if correction["status"] in ["accepted", "rewritten"]:
                corrected.append(record)

        return corrected

    def _run_content_filter(self, records: list, intent_result: dict) -> list:
        filter_agent = ContentFilterAgent(min_quality_score=55)
        allowed, rejected = filter_agent.filter_batch(records)
        
        filtered = [r for r in allowed if r.get("quality_score", 0) >= 50]
        
        return filtered

    def _run_storage(self, records: list, domain: str, job_id: str, intent_result: dict) -> dict:
        agent = StorageAgent(
            name="storage",
            domain=domain,
            job_id=job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus
        )
        config_with_intent = {**self.config, "intent": intent_result, "output_dir": self.config.get("outputDir", str(Path.cwd()))}
        return agent.store(records, config_with_intent, domain, job_id)


def main():
    parser = argparse.ArgumentParser(description="CODOZ Orchestrator v3.0 - Production Pipeline")
    parser.add_argument("--config", required=True, help="Path to config")
    args = parser.parse_args()
    
    try:
        orchestrator = Orchestrator(args.config)
        results = orchestrator.run()
        
        print("\n" + "="*50)
        print("CODOZ Pipeline Complete")
        print("="*50)
        
        for domain, result in results.items():
            if "error" in result:
                print(f"  {domain}: ERROR - {result['error']}")
            else:
                print(f"  {domain}:")
                print(f"    - Records: {result.get('records', 0)}")
                print(f"    - Quality: {result.get('quality_score', 0)}")
                paths = result.get('output_paths', [])
                if paths:
                    print(f"    - Output ({len(paths)} file(s)):")
                    for p in paths:
                        print(f"      • {p}")
                else:
                    print(f"    - Output: {result.get('output_path', 'N/A')}")
        
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
