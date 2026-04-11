"""
Packager Agent — Production-grade dataset packaging with standardization.

Output Schema (SaaS-ready):
{
  "id": "...",
  "domain": "medical",
  "subdomain": "diabetes",
  "intent": "diabetes",
  "type": "condition_overview",
  "title": "...",
  "content": "...",
  "keywords": ["..."],
  "source": "...",
  "language": "en",
  "quality_score": 0-100,
  "clean": true
}
"""

import json
import uuid
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))

from .base_agent import BaseAgent
from tools.dataset_normalizer import DatasetNormalizer


class PackagerAgent(BaseAgent):
    """Production-grade dataset packaging with standardization."""

    STOPWORDS = {
        'the', 'and', 'is', 'in', 'to', 'of', 'a', 'for', 'on', 'with',
        'by', 'at', 'from', 'or', 'an', 'as', 'are', 'was', 'be', 'this'
    }

    def run(self, validated: dict, config: dict, job_id: str, domain: str) -> dict:
        config["domain"] = domain
        return self.package(validated, config, job_id)

    def package(self, validated: dict, config: dict, job_id: str) -> dict:
        records = validated.get("records", [])
        domain = config.get("domain", "unknown")
        intent_data = config.get("intent", {})

        refined_domain = intent_data.get("refined_domain", domain)

        dataset_dir = Path.cwd() / "dataset"
        dataset_dir.mkdir(parents=True, exist_ok=True)

        normalizer = DatasetNormalizer()

        normalized_records = []
        for record in records:
            normalized = normalizer.normalize_record(record)
            normalized["intent"] = intent_data.get("sub_domain", refined_domain)
            normalized_records.append(normalized)

        output_path = dataset_dir / f"{refined_domain}.json"

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(normalized_records, f, indent=2, ensure_ascii=False)

        stats = normalizer.get_stats()
        avg_score = sum(r.get("quality_score", 0) for r in normalized_records) / max(len(normalized_records), 1)

        result = {
            "output_path": str(output_path),
            "records": len(normalized_records),
            "domain": refined_domain,
            "quality_score": int(avg_score),
            "stats": stats
        }

        self.emit("packager:completed", {
            "domain": refined_domain,
            "intent": intent_data.get("sub_domain", "general"),
            "output": str(output_path),
            "records": len(normalized_records),
            "stats": stats
        })

        return result
