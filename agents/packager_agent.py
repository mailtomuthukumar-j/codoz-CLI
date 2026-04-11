"""
Packager Agent — Save datasets to dataset/ folder.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from .base_agent import BaseAgent


class PackagerAgent(BaseAgent):
    """Packages datasets to dataset/ folder as domain.json files."""

    def run(self, validated: dict, config: dict, job_id: str, domain: str) -> str:
        config["domain"] = domain
        return self.package(validated, config, job_id)

    def package(self, validated: dict, config: dict, job_id: str) -> str:
        records = validated["records"]
        domain = config.get("domain", "unknown")
        size = len(records)

        dataset_dir = Path.cwd() / "dataset"
        dataset_dir.mkdir(parents=True, exist_ok=True)

        structured = self._structure(records, domain, config)
        output_path = dataset_dir / f"{domain}.json"
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(structured, f, indent=2, ensure_ascii=False)

        self.emit("packager:completed", {
            "domain": domain,
            "output": str(output_path),
            "records": size
        })

        return str(output_path)

    def _structure(self, records: list[dict], domain: str, config: dict) -> list[dict]:
        result = []
        for i, r in enumerate(records, 1):
            text = r.get("text", "")
            first_words = " ".join(text.split()[:5]).title()
            
            record = {
                "id": i,
                "topic": first_words if first_words else f"{domain.title()} Record {i}",
                "content": text,
                "category": r.get("category", "general"),
                "domain": domain,
            }
            
            if config.get("includeSources"):
                record["source"] = r.get("source", "")
            
            result.append(record)
        
        return result
