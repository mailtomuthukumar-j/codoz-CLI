"""
Storage Agent — Scalable dataset storage for ML training.

CODOZ generates TRAINING DATA ONLY:
- Machine Learning models
- LLM fine-tuning
- RAG systems
- AI agents

STORAGE DECISION ENGINE:
- IF size <= 1000 → single JSON file (dataset/<domain>.json)
- IF size > 1000 AND <= 50000 → multi JSON files (dataset/<domain>/part_N.json)
- IF size > 50000 → Database + Vector Store (storage/ directory)

Training record format:
{
  "meta": { "id", "dataset_id", "user_id", "timestamp", "source" },
  "instruction": "Training prompt...",
  "context": { domain, subdomain, intent, type, quality_score },
  "response": { content, facts, concepts }
}
"""

import json
import os
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .base_agent import BaseAgent
from .training_formatter_agent import TrainingFormatterAgent

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from tools.output_formatter import OutputFormatter, export_dataset


class StorageAgent(BaseAgent):
    """
    Scalable Storage Agent — Smart storage based on dataset size.
    """

    SMALL_SCALE_THRESHOLD = 1000
    MEDIUM_SCALE_THRESHOLD = 50000

    def __init__(self, name: str, domain: str, job_id: str, memory, registry, bus):
        super().__init__(name, domain, job_id, memory, registry, bus)
        self.base_dir = Path.cwd() / "dataset"
        self.stats = {
            "files_written": 0,
            "records_stored": 0,
            "metadata_created": 0,
            "errors": 0,
            "storage_mode": "unknown"
        }

    def run(self, records: List[dict], config: dict, domain: str, job_id: str) -> dict:
        return self.store(records, config, domain, job_id)

    def store(self, records: List[dict], config: dict, domain: str, job_id: str) -> dict:
        self.emit("agent:started", {"agent": "storage", "domain": domain})
        self.log_step(f"Storing {len(records)} records as ML training data...")

        if records:
            r = records[0]
            self.log_step(f"First record keys: {list(r.keys())}")
            self.log_step(f"Has 'explanation': {'explanation' in r}")
            self.log_step(f"Has 'content': {'content' in r}")
            self.log_step(f"Has 'text': {'text' in r}")
            self.log_step(f"First record explanation[:80]: {str(r.get('explanation', 'MISSING'))[:80]}")

        intent = config.get("intent", {})
        primary_domain = intent.get("primary_domain", domain)
        subdomain = intent.get("sub_domain", "general")
        refined_domain = intent.get("refined_domain", f"{primary_domain}_{subdomain}")
        formats = config.get("formats", ["json"])
        intent_str = intent.get("intent", refined_domain)
        output_dir = config.get("output_dir", str(self.base_dir))
        
        self.base_dir = Path(output_dir) / "dataset"
        
        self.log_step(f"Config formats received: {formats}")
        self.log_step(f"Output directory: {self.base_dir}")
        self.log_step(f"Storing as ML training data in: {', '.join(formats)}")

        self.base_dir.mkdir(parents=True, exist_ok=True)

        formatter = OutputFormatter(formats[0] if formats else "json")
        ml_records = formatter.format_records(records, primary_domain, intent_str)

        export_results = {}
        for fmt in formats:
            try:
                fmt_formatter = OutputFormatter(fmt)
                output_path = str(self.base_dir / f"{refined_domain}.{fmt}")
                result = fmt_formatter.save(ml_records, output_path)
                export_results[fmt] = result
            except Exception as e:
                export_results[fmt] = {"error": str(e)}

        primary_format = formats[0] if formats else "json"
        primary_result = export_results.get(primary_format, export_results.get("json", {}))

        all_paths = [r.get("path", "") for r in export_results.values() if r.get("path")]

        self.stats["files_written"] = len(export_results)
        self.stats["records_stored"] = len(ml_records)

        self.log_step(f"Exported in {len(export_results)} formats: {list(export_results.keys())}")

        return {
            "output_path": primary_result.get("path", str(self.base_dir / f"{refined_domain}.json")),
            "output_paths": all_paths,
            "records": len(ml_records),
            "avg_quality": sum(r.get("quality_score", 80) for r in ml_records) / max(len(ml_records), 1),
            "domain": primary_domain,
            "subdomain": subdomain,
            "dataset_id": f"DS{datetime.now().strftime('%Y%m%d')}{hashlib.md5(job_id.encode()).hexdigest()[:6].upper()}",
            "storage_mode": "multi_format",
            "formats": export_results
        }

    def _store_single_file(self, records: List[dict], primary_domain: str, subdomain: str,
                           refined_domain: str, intent: dict, job_id: str, dataset_id: str) -> dict:
        """Small scale (≤1000): Single JSON file - ML training format"""
        self.stats["storage_mode"] = "single_file"
        self.log_step("Storage mode: SINGLE FILE (ML training)")

        output_path = self.base_dir / f"{refined_domain}.json"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        all_records = records

        output_path.write_text(
            json.dumps(all_records, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        avg_quality = sum(r.get("context", {}).get("quality_score", 0) for r in all_records) / max(len(all_records), 1)

        self.stats["files_written"] = 1
        self.stats["records_stored"] = len(all_records)

        self.log_step(f"Stored: {output_path} ({len(all_records)} training records)")

        return {
            "output_path": str(output_path),
            "records": len(all_records),
            "avg_quality": round(avg_quality, 1),
            "domain": primary_domain,
            "subdomain": subdomain,
            "dataset_id": dataset_id,
            "storage_mode": "single_file",
            "training_format": True
        }

    def _store_multi_file(self, records: List[dict], primary_domain: str, subdomain: str,
                          refined_domain: str, intent: dict, job_id: str, dataset_id: str) -> dict:
        """Medium scale (1001-50000): Multi JSON files - ML training"""
        self.stats["storage_mode"] = "multi_file"
        self.log_step("Storage mode: MULTI FILE (ML training)")

        domain_folder = self.base_dir / refined_domain
        domain_folder.mkdir(parents=True, exist_ok=True)

        chunk_size = 1000
        chunks = [records[i:i+chunk_size] for i in range(0, len(records), chunk_size)]

        all_record_count = 0
        part_paths = []

        for idx, chunk in enumerate(chunks, 1):
            part_path = domain_folder / f"part_{idx}.json"

            part_path.write_text(
                json.dumps(chunk, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )

            part_paths.append(str(part_path))
            all_record_count += len(chunk)

        meta_path = domain_folder / "meta.json"
        metadata = {
            "domain": primary_domain,
            "subdomain": subdomain,
            "refined_domain": refined_domain,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "job_id": job_id,
            "total_records": all_record_count,
            "total_parts": len(chunks),
            "chunk_size": chunk_size,
            "parts": [{"part": i+1, "file": p} for i, p in enumerate(part_paths)],
            "storage_mode": "multi_file"
        }
        
        meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        self.stats["files_written"] = len(chunks) + 1
        self.stats["records_stored"] = all_record_count
        self.stats["metadata_created"] = 1

        self.log_step(f"Stored: {len(chunks)} parts in {domain_folder}")

        return {
            "output_path": str(domain_folder),
            "parts": part_paths,
            "metadata_path": str(meta_path),
            "records": all_record_count,
            "total_parts": len(chunks),
            "domain": primary_domain,
            "subdomain": subdomain,
            "storage_mode": "multi_file"
        }

    def _store_large_scale(self, records: List[dict], primary_domain: str, subdomain: str,
                           refined_domain: str, intent: dict, job_id: str, dataset_id: str) -> dict:
        """Large scale (>50000): Database + Vector Store - ML training"""
        self.stats["storage_mode"] = "db_vector"
        self.log_step("Storage mode: DB + VECTOR STORE (ML training)")

        storage_dir = Path.cwd() / "storage"
        db_dir = storage_dir / "database"
        vector_dir = storage_dir / "vector_store"
        meta_dir = storage_dir / "metadata"

        for d in [storage_dir, db_dir, vector_dir, meta_dir]:
            d.mkdir(parents=True, exist_ok=True)

        db_path = db_dir / f"{refined_domain}_{job_id}.json"
        db_path.write_text(
            json.dumps(records, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        metadata = {
            "domain": primary_domain,
            "subdomain": subdomain,
            "refined_domain": refined_domain,
            "dataset_id": dataset_id,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "job_id": job_id,
            "total_records": len(records),
            "storage_mode": "db_vector",
            "db_path": str(db_path),
            "vector_store_path": str(vector_dir),
            "requires_embedding": True,
            "indexes": ["domain", "subdomain", "intent", "quality_score", "type"]
        }

        meta_path = meta_dir / f"{refined_domain}.meta.json"
        meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        self.stats["files_written"] = 1
        self.stats["records_stored"] = len(records)
        self.stats["metadata_created"] = 1

        self.log_step(f"Large dataset: {len(records)} training records stored to {db_dir}")

        return {
            "output_path": str(storage_dir),
            "db_path": str(db_path),
            "vector_store_path": str(vector_dir),
            "metadata_path": str(meta_path),
            "records": len(records),
            "domain": primary_domain,
            "subdomain": subdomain,
            "storage_mode": "db_vector"
        }

    def _normalize_record(self, record: dict, domain: str, subdomain: str, intent: dict) -> dict:
        """Normalize record to production schema"""
        import uuid
        
        record_id = record.get("id", "") or str(uuid.uuid4())[:8]
        
        if len(record_id) > 8 and "-" in record_id:
            record_id = record_id[:8]

        content = record.get("explanation", record.get("text", ""))
        title = record.get("title", "")
        
        if not title and content:
            sentences = content.split(".")
            if sentences:
                title = sentences[0].strip()[:100]

        keywords = record.get("keywords", [])
        if not keywords or len(keywords) < 3:
            keywords = self._extract_keywords(content, domain, subdomain)

        quality_score = record.get("quality_score", 70)
        if quality_score > 1:
            quality_score = int(quality_score)

        return {
            "id": record_id,
            "domain": domain,
            "subdomain": subdomain,
            "intent": intent.get("intent", subdomain),
            "type": record.get("type", record.get("category", "information")),
            "title": title[:120] if title else "Untitled",
            "content": content,
            "keywords": keywords[:12],
            "source": record.get("source", ""),
            "language": "en",
            "quality_score": quality_score,
            "clean": True
        }

    def _extract_keywords(self, content: str, domain: str, subdomain: str) -> List[str]:
        """Extract keywords from content"""
        import re
        
        words = re.findall(r'\b[a-z]{4,}\b', content.lower())
        
        stopwords = {
            'the', 'and', 'is', 'in', 'to', 'of', 'a', 'for', 'on', 'with',
            'by', 'at', 'from', 'or', 'an', 'as', 'are', 'was', 'be', 'this',
            'that', 'it', 'not', 'have', 'has', 'had', 'but', 'will', 'can',
            'your', 'you', 'all', 'may', 'more', 'been', 'than', 'they'
        }
        
        word_freq = {}
        for word in words:
            if word not in stopwords:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        keywords = [word for word, _ in sorted_words[:12]]
        
        if subdomain and subdomain != "general" and subdomain not in keywords:
            keywords = [subdomain] + keywords[:11]
        
        return keywords if keywords else [domain]

    def get_stats(self) -> Dict:
        return self.stats

    def list_datasets(self) -> List[Dict]:
        """List all datasets"""
        datasets = []
        if not self.base_dir.exists():
            return datasets

        for item in self.base_dir.iterdir():
            if item.is_file() and item.suffix == ".json":
                try:
                    records = json.loads(item.read_text(encoding="utf-8"))
                    datasets.append({
                        "path": str(item),
                        "domain": item.stem,
                        "subdomain": "general",
                        "record_count": len(records) if isinstance(records, list) else 0,
                        "storage_mode": "single_file"
                    })
                except (json.JSONDecodeError, OSError):
                    continue
            elif item.is_dir():
                meta_file = item / "meta.json"
                if meta_file.exists():
                    try:
                        meta = json.loads(meta_file.read_text(encoding="utf-8"))
                        datasets.append({
                            "path": str(item),
                            "domain": meta.get("domain", item.name),
                            "subdomain": meta.get("subdomain", "general"),
                            "record_count": meta.get("total_records", 0),
                            "storage_mode": "multi_file",
                            "parts": meta.get("total_parts", 0)
                        })
                    except (json.JSONDecodeError, OSError):
                        continue

        return sorted(datasets, key=lambda x: x.get("record_count", 0), reverse=True)
