"""
Storage Agent — Production-grade dataset storage with nested structure.

Output Structure:
dataset/
├── medical/
│   ├── diabetes.json
│   ├── cardiology.json
│   └── general.json
├── technology/
│   ├── programming.json
│   └── ai_ml.json
├── finance/
│   └── general.json
└── general/
    └── general.json

Each file contains validated, filtered records in production schema:
{
  "id": "...",
  "domain": "...",
  "subdomain": "...",
  "intent": "...",
  "type": "...",
  "title": "...",
  "content": "...",
  "keywords": [...],
  "source": "...",
  "language": "en",
  "quality_score": 0-100,
  "clean": true
}

Metadata file (dataset.json) stored alongside:
{
  "domain": "...",
  "subdomain": "...",
  "generated_at": "...",
  "record_count": ...,
  "avg_quality": ...,
  "filters_applied": {...}
}
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .base_agent import BaseAgent


class StorageAgent(BaseAgent):
    """
    Storage Agent — Manages dataset storage with hierarchical folder structure.
    """

    def __init__(self, name: str, domain: str, job_id: str, memory, registry, bus):
        super().__init__(name, domain, job_id, memory, registry, bus)
        self.base_dir = Path.cwd() / "dataset"
        self.stats = {
            "files_written": 0,
            "records_stored": 0,
            "metadata_created": 0,
            "errors": 0
        }

    def run(self, records: List[dict], config: dict, domain: str, job_id: str) -> dict:
        return self.store(records, config, domain, job_id)

    def store(self, records: List[dict], config: dict, domain: str, job_id: str) -> dict:
        self.emit("agent:started", {"agent": "storage", "domain": domain})
        self.log_step(f"Storing {len(records)} records...")

        refined_domain = config.get("intent", {}).get("refined_domain", domain)
        primary_domain = config.get("intent", {}).get("primary_domain", "general")
        subdomain = config.get("intent", {}).get("sub_domain", "general")

        domain_folder = self._get_domain_folder(primary_domain)

        output_path = domain_folder / f"{subdomain}.json"
        metadata_path = domain_folder / f"{subdomain}.meta.json"

        try:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            domain_folder.mkdir(parents=True, exist_ok=True)

            self._write_records(records, output_path)

            avg_quality = sum(r.get("quality_score", 0) for r in records) / max(len(records), 1)

            metadata = {
                "domain": primary_domain,
                "subdomain": subdomain,
                "refined_domain": refined_domain,
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "job_id": job_id,
                "record_count": len(records),
                "avg_quality": round(avg_quality, 1),
                "quality_distribution": self._get_quality_distribution(records),
                "type_distribution": self._get_type_distribution(records),
                "source_count": len(set(r.get("source", "") for r in records if r.get("source"))),
                "filters_applied": {
                    "min_quality": 70,
                    "content_filter": True,
                    "ad_filter": True,
                    "forum_filter": True
                }
            }

            self._write_metadata(metadata, metadata_path)

            self.stats["files_written"] += 1
            self.stats["records_stored"] += len(records)
            self.stats["metadata_created"] += 1

            self.log_step(f"Stored: {output_path}")
            self.log_step(f"Records: {len(records)}, Avg Quality: {avg_quality:.1f}")

            self.emit("storage:completed", {
                "path": str(output_path),
                "records": len(records),
                "quality": avg_quality
            })

            return {
                "output_path": str(output_path),
                "metadata_path": str(metadata_path),
                "records": len(records),
                "avg_quality": round(avg_quality, 1),
                "domain": primary_domain,
                "subdomain": subdomain
            }

        except Exception as e:
            self.stats["errors"] += 1
            self.log_step(f"Storage error: {e}", level="error")
            raise

    def _get_domain_folder(self, domain: str) -> Path:
        folder_map = {
            "medical": "medical",
            "health": "medical",
            "finance": "finance",
            "financial": "finance",
            "technology": "technology",
            "tech": "technology",
            "education": "education",
            "learning": "education",
            "science": "science",
            "food": "food",
            "nutrition": "food",
            "sports": "sports",
            "law": "legal",
            "legal": "legal",
            "psychology": "psychology",
            "environment": "environment",
            "climate": "environment",
        }

        folder_name = folder_map.get(domain.lower(), "general")
        return self.base_dir / folder_name

    def _write_records(self, records: List[dict], path: Path):
        existing = []
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
                existing_ids = {r.get("id") for r in existing}
                records = [r for r in records if r.get("id") not in existing_ids]
            except json.JSONDecodeError:
                existing = []

        all_records = existing + records

        path.write_text(
            json.dumps(all_records, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    def _write_metadata(self, metadata: dict, path: Path):
        path.write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    def _get_quality_distribution(self, records: List[dict]) -> Dict:
        distribution = {"high": 0, "good": 0, "medium": 0, "low": 0}
        for r in records:
            score = r.get("quality_score", 0)
            if score >= 90:
                distribution["high"] += 1
            elif score >= 70:
                distribution["good"] += 1
            elif score >= 50:
                distribution["medium"] += 1
            else:
                distribution["low"] += 1
        return distribution

    def _get_type_distribution(self, records: List[dict]) -> Dict:
        dist = {}
        for r in records:
            t = r.get("type", "unknown")
            dist[t] = dist.get(t, 0) + 1
        return dist

    def get_stats(self) -> Dict:
        return self.stats

    def list_datasets(self) -> List[Dict]:
        datasets = []
        if not self.base_dir.exists():
            return datasets

        for domain_dir in self.base_dir.iterdir():
            if domain_dir.is_dir():
                for file in domain_dir.glob("*.json"):
                    if not file.name.endswith(".meta.json"):
                        try:
                            records = json.loads(file.read_text(encoding="utf-8"))
                            meta_file = file.with_suffix(".meta.json")
                            metadata = {}
                            if meta_file.exists():
                                metadata = json.loads(meta_file.read_text(encoding="utf-8"))

                            datasets.append({
                                "path": str(file),
                                "domain": domain_dir.name,
                                "subdomain": file.stem,
                                "record_count": len(records) if isinstance(records, list) else 0,
                                "generated_at": metadata.get("generated_at", "unknown"),
                                "avg_quality": metadata.get("avg_quality", 0)
                            })
                        except (json.JSONDecodeError, OSError):
                            continue

        return sorted(datasets, key=lambda x: x.get("generated_at", ""), reverse=True)

    def delete_dataset(self, domain: str, subdomain: str) -> bool:
        domain_folder = self._get_domain_folder(domain)
        file_path = domain_folder / f"{subdomain}.json"
        meta_path = domain_folder / f"{subdomain}.meta.json"

        deleted = False
        if file_path.exists():
            file_path.unlink()
            deleted = True
        if meta_path.exists():
            meta_path.unlink()

        return deleted
