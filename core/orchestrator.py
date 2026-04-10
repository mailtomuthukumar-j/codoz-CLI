"""
Orchestrator — Main controller for the CODOZ Agent system.

Coordinates all agents, manages job execution, and handles the complete
pipeline from planning to packaging.
"""

import argparse
import json
import logging
import sys
import traceback
import io
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, str(Path(__file__).parent.parent))

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from core.job_queue import JobQueue
from core.agent_memory import AgentMemory
from core.tool_registry import get_tool_registry
from core.event_bus import get_event_bus, JOB_STARTED, JOB_COMPLETED, JOB_FAILED
from core.user_config import USER_LOGS_DIR, USER_OUTPUT_DIR

from agents.planner_agent import PlannerAgent
from agents.discovery_agent import DiscoveryAgent
from agents.scraper_agent import ScraperAgent
from agents.cleaner_agent import CleanerAgent
from agents.classifier_agent import ClassifierAgent
from agents.validator_agent import ValidatorAgent
from agents.packager_agent import PackagerAgent


def safe_print(text: str) -> None:
    """Print text safely handling encoding issues."""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('utf-8', errors='replace').decode('utf-8'))


def setup_logging(job_id: str) -> logging.Logger:
    """Configure logging for the orchestrator using user-specific directory."""
    log_dir = USER_LOGS_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logger = logging.getLogger("codoz.orchestrator")
    logger.setLevel(logging.INFO)
    
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    file_handler = logging.FileHandler(
        log_dir / f"codoz.log",
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(message)s',
        datefmt='%H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    job_handler = logging.FileHandler(
        log_dir / f"{job_id}.log",
        encoding="utf-8"
    )
    job_handler.setLevel(logging.DEBUG)
    job_handler.setFormatter(formatter)
    logger.addHandler(job_handler)
    
    return logger


class Orchestrator:
    """
    Main orchestrator that coordinates the agent pipeline.
    
    Flow:
    1. Load configuration
    2. Initialize core components
    3. Create jobs in queue
    4. Execute pipelines (parallel or sequential)
    5. Generate consolidated summary
    """

    def __init__(self, config_path: str):
        """
        Initialize the orchestrator.
        
        Args:
            config_path: Path to config.json
        """
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.job_id = self.config.get("jobId", "unknown")
        
        self.logger = setup_logging(self.job_id)
        
        self.registry = get_tool_registry()
        self.memory = AgentMemory()
        self.bus = get_event_bus()
        self.queue = JobQueue()
        
        self._setup_event_handlers()
        
        self.logger.info(f"Orchestrator initialized for job {self.job_id}")

    def _load_config(self) -> dict:
        """Load configuration from JSON file."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config not found: {self.config_path}")
        
        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _setup_event_handlers(self) -> None:
        """Set up event bus handlers for monitoring."""
        def on_job_started(event_type, payload):
            self.logger.info(f"[{payload.get('domain', 'unknown')}] Job started")
        
        def on_job_completed(event_type, payload):
            self.logger.info(
                f"[{payload.get('domain', 'unknown')}] Job completed "
                f"(score: {payload.get('quality_score', 0)})"
            )
        
        def on_job_failed(event_type, payload):
            self.logger.error(
                f"[{payload.get('domain', 'unknown')}] Job failed: "
                f"{payload.get('error', 'Unknown error')}"
            )
        
        def on_quality_warning(event_type, payload):
            self.logger.warning(
                f"[{payload.get('domain', 'unknown')}] Quality warning: "
                f"score {payload.get('score', 0)}"
            )
        
        self.bus.subscribe(JOB_STARTED, on_job_started)
        self.bus.subscribe(JOB_COMPLETED, on_job_completed)
        self.bus.subscribe(JOB_FAILED, on_job_failed)
        self.bus.subscribe("quality:warning", on_quality_warning)

    def run(self) -> dict:
        """
        Execute the complete pipeline for all domains.
        
        Returns:
            Dictionary with results for each domain
        """
        domains = self.config.get("domains", [])
        parallel = self.config.get("parallel", False)
        max_workers = self.config.get("maxParallelJobs", 3)
        
        self.logger.info(f"Starting pipeline for {len(domains)} domain(s)")
        self.logger.info(f"Parallel mode: {parallel}, max workers: {max_workers}")
        
        results = {}
        
        if parallel:
            results = self._run_parallel(domains, max_workers)
        else:
            results = self._run_sequential(domains)
        
        self._print_summary(results)
        
        return results

    def _run_sequential(self, domains: list[str]) -> dict:
        """Run domains sequentially."""
        results = {}
        
        for domain in domains:
            self.logger.info(f"Processing domain: {domain}")
            try:
                result = self._run_domain_pipeline(domain)
                results[domain] = result
            except Exception as e:
                self.logger.error(f"Domain {domain} failed: {e}")
                results[domain] = {"error": str(e), "traceback": traceback.format_exc()}
        
        return results

    def _run_parallel(self, domains: list[str], max_workers: int) -> dict:
        """Run domains in parallel using ThreadPoolExecutor."""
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
                    self.logger.error(f"Domain {domain} failed: {e}")
                    results[domain] = {"error": str(e), "traceback": traceback.format_exc()}
        
        return results

    def _run_domain_pipeline(self, domain: str) -> dict:
        """
        Execute the complete pipeline for a single domain.
        
        Args:
            domain: Domain to process
            
        Returns:
            Pipeline result dictionary
        """
        job_id = f"{self.job_id}_{domain}"
        
        self.queue.create_job(job_id, domain, {**self.config, "domain": domain})
        self.bus.emit(JOB_STARTED, {"job_id": job_id, "domain": domain})
        
        safe_print(f"\n{'='*60}")
        safe_print(f"  Domain: {domain.upper()}")
        safe_print(f"{'='*60}")
        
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
        
        classified_data = self._run_classifier(clean_data, domain)
        
        validated = self._run_validator(classified_data, domain, plan["target_size"])
        
        output_path = self._run_packager(validated, domain, job_id)
        
        self.queue.update_job(
            job_id,
            status="done",
            progress=100,
            result_path=output_path,
            quality_score=validated["score"]
        )
        
        self.bus.emit(JOB_COMPLETED, {
            "job_id": job_id,
            "domain": domain,
            "quality_score": validated["score"],
            "output": output_path
        })
        
        return {
            "domain": domain,
            "records": len(classified_data),
            "quality_score": validated["score"],
            "output_path": output_path,
            "sources": len(sources)
        }

    def _run_planner(self, domain: str) -> dict:
        """Run the planner agent."""
        safe_print(f"\n  [Planner] Building execution plan for: {domain}")
        
        agent = PlannerAgent(
            name="planner",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        plan = agent.run(domain, self.config)
        
        safe_print(f"  Sources needed: {plan['sources_needed']}")
        safe_print(f"  Strategy: {plan['strategy']}")
        safe_print(f"  Agents: {', '.join(plan['agents'])}")
        
        return plan

    def _run_discovery(self, domain: str, count_needed: int) -> list[str]:
        """Run the discovery agent."""
        safe_print(f"\n  [Discovery] Searching for sources: {domain} (need {count_needed})")
        
        agent = DiscoveryAgent(
            name="discovery",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        sources = agent.run(domain, count_needed)
        
        safe_print(f"  Found {len(sources)} valid sources")
        
        return sources

    def _run_scraper(self, sources: list[str], domain: str, plan: dict) -> list[dict]:
        """Run the scraper agent."""
        workers = plan.get("scraper_workers", 4)
        target_size = plan.get("target_size", 500)
        
        safe_print(f"\n  [Scraper] Scraping {len(sources)} sources with {workers} workers...")
        
        agent = ScraperAgent(
            name="scraper",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        raw_data = agent.run(sources, domain, target_size, workers)
        
        safe_print(f"  Scraped {len(raw_data)} raw records")
        
        return raw_data

    def _run_cleaner(self, raw_data: list[dict]) -> list[dict]:
        """Run the cleaner agent."""
        safe_print(f"\n  [Cleaner] Cleaning {len(raw_data)} raw items...")
        
        agent = CleanerAgent(
            name="cleaner",
            domain="",
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        clean_data = agent.run(raw_data)
        
        safe_print(f"  Cleaned: {len(raw_data)} raw -> {len(clean_data)} clean records")
        
        return clean_data

    def _run_classifier(self, clean_data: list[dict], domain: str) -> list[dict]:
        """Run the classifier agent."""
        safe_print(f"\n  [Classifier] Classifying {len(clean_data)} records...")
        
        agent = ClassifierAgent(
            name="classifier",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        classified = agent.run(clean_data, domain)
        
        categories = set(r.get("category", "general") for r in classified)
        safe_print(f"  Classified into {len(categories)} categories")
        
        return classified

    def _run_validator(self, classified_data: list[dict], domain: str, target_size: int) -> dict:
        """Run the validator agent."""
        safe_print(f"\n  [Validator] Validating dataset...")
        
        agent = ValidatorAgent(
            name="validator",
            domain=domain,
            job_id=self.job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        validated = agent.run(classified_data, domain, target_size)
        
        safe_print(f"  Quality score: {validated['score']}/100")
        
        if validated["report"].get("issues"):
            for issue in validated["report"]["issues"]:
                safe_print(f"     Warning: {issue}")
        
        return validated

    def _run_packager(self, validated: dict, domain: str, job_id: str) -> str:
        """Run the packager agent."""
        safe_print(f"\n  [Packager] Packaging dataset...")
        
        config_with_original_job = {**self.config, "originalJobId": self.job_id}
        
        agent = PackagerAgent(
            name="packager",
            domain=domain,
            job_id=job_id,
            memory=self.memory,
            registry=self.registry,
            bus=self.bus,
            logger=self.logger
        )
        
        output_path = agent.run(validated, config_with_original_job, job_id, domain)
        
        safe_print(f"  Dataset saved -> {output_path}")
        
        return output_path

    def _print_summary(self, results: dict) -> None:
        """Print consolidated results table."""
        safe_print("\n" + "=" * 80)
        safe_print("  CODOZ AGENT - PIPELINE COMPLETE")
        safe_print("=" * 80)
        safe_print("")
        safe_print(f"  {'Domain':<20} {'Records':<10} {'Quality':<10} {'Sources':<10} {'Status':<15}")
        safe_print(f"  {'-'*20} {'-'*10} {'-'*10} {'-'*10} {'-'*15}")
        
        for domain, result in results.items():
            if "error" in result:
                status = "FAILED"
                records = "-"
                quality = "-"
                sources = "-"
            else:
                status = "SUCCESS"
                records = str(result.get("records", "-"))
                quality = f"{result.get('quality_score', 0)}/100"
                sources = str(result.get("sources", "-"))
            
            safe_print(f"  {domain:<20} {records:<10} {quality:<10} {sources:<10} {status:<15}")
        
        safe_print("")
        
        successful = sum(1 for r in results.values() if "error" not in r)
        safe_print(f"  Summary: {successful}/{len(results)} domains completed successfully")
        safe_print("=" * 80)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="CODOZ Agent Orchestrator")
    parser.add_argument("--config", required=True, help="Path to config.json")
    
    args = parser.parse_args()
    
    try:
        orchestrator = Orchestrator(args.config)
        results = orchestrator.run()
        
        has_errors = any("error" in r for r in results.values())
        sys.exit(1 if has_errors else 0)
        
    except Exception as e:
        safe_print(f"\n[ERROR] Orchestrator failed: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
