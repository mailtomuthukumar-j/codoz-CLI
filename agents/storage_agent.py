"""
Storage Agent — Scalable dataset storage system.

STORAGE DECISION ENGINE:
- IF size <= 1000 → single JSON file (dataset/<domain>.json)
- IF size > 1000 AND <= 50000 → multi JSON files (dataset/<domain>/part_N.json)
- IF size > 50000 → Database + Vector Store (storage/ directory)

Each record follows production schema:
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
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .base_agent import BaseAgent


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
        self.log_step(f"Storing {len(records)} records...")

        intent = config.get("intent", {})
        primary_domain = intent.get("primary_domain", domain)
        subdomain = intent.get("sub_domain", "general")
        refined_domain = intent.get("refined_domain", f"{primary_domain}_{subdomain}")

        record_count = len(records)
        
        if record_count <= self.SMALL_SCALE_THRESHOLD:
            return self._store_single_file(records, primary_domain, subdomain, refined_domain, intent, job_id)
        elif record_count <= self.MEDIUM_SCALE_THRESHOLD:
            return self._store_multi_file(records, primary_domain, subdomain, refined_domain, intent, job_id)
        else:
            return self._store_large_scale(records, primary_domain, subdomain, refined_domain, intent, job_id)

    def _store_single_file(self, records: List[dict], primary_domain: str, subdomain: str, 
                           refined_domain: str, intent: dict, job_id: str) -> dict:
        """Small scale (≤1000): Single JSON file"""
        self.stats["storage_mode"] = "single_file"
        self.log_step("Storage mode: SINGLE FILE (small scale)")

        output_path = self.base_dir / f"{refined_domain}.json"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        normalized_records = [self._normalize_record(r, primary_domain, subdomain, intent) for r in records]

        existing = []
        if output_path.exists():
            try:
                existing = json.loads(output_path.read_text(encoding="utf-8"))
                existing_ids = {rec.get("id") for rec in existing if rec.get("id")}
                normalized_records = [r for r in normalized_records if r.get("id") not in existing_ids]
            except json.JSONDecodeError:
                pass

        all_records = existing + normalized_records

        output_path.write_text(
            json.dumps(all_records, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        avg_quality = sum(r.get("quality_score", 0) for r in all_records) / max(len(all_records), 1)

        self.stats["files_written"] = 1
        self.stats["records_stored"] = len(all_records)

        self.log_step(f"Stored: {output_path} ({len(all_records)} records)")

        return {
            "output_path": str(output_path),
            "records": len(all_records),
            "avg_quality": round(avg_quality, 1),
            "domain": primary_domain,
            "subdomain": subdomain,
            "storage_mode": "single_file"
        }

    def _store_multi_file(self, records: List[dict], primary_domain: str, subdomain: str,
                          refined_domain: str, intent: dict, job_id: str) -> dict:
        """Medium scale (1001-50000): Multi JSON files"""
        self.stats["storage_mode"] = "multi_file"
        self.log_step("Storage mode: MULTI FILE (medium scale)")

        domain_folder = self.base_dir / refined_domain
        domain_folder.mkdir(parents=True, exist_ok=True)

        chunk_size = 1000
        chunks = [records[i:i+chunk_size] for i in range(0, len(records), chunk_size)]

        all_record_count = 0
        part_paths = []

        for idx, chunk in enumerate(chunks, 1):
            part_path = domain_folder / f"part_{idx}.json"
            
            normalized_chunk = [self._normalize_record(r, primary_domain, subdomain, intent) for r in chunk]
            
            part_path.write_text(
                json.dumps(normalized_chunk, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            
            part_paths.append(str(part_path))
            all_record_count += len(normalized_chunk)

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
                           refined_domain: str, intent: dict, job_id: str) -> dict:
        """Large scale (>50000): Database + Vector Store"""
        self.stats["storage_mode"] = "db_vector"
        self.log_step("Storage mode: DB + VECTOR STORE (large scale)")

        storage_dir = Path.cwd() / "storage"
        db_dir = storage_dir / "database"
        vector_dir = storage_dir / "vector_store"
        meta_dir = storage_dir / "metadata"

        for d in [storage_dir, db_dir, vector_dir, meta_dir]:
            d.mkdir(parents=True, exist_ok=True)

        normalized_records = [self._normalize_record(r, primary_domain, subdomain, intent) for r in records]

        db_path = db_dir / f"{refined_domain}_{job_id}.json"
        db_path.write_text(
            json.dumps(normalized_records, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        metadata = {
            "domain": primary_domain,
            "subdomain": subdomain,
            "refined_domain": refined_domain,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "job_id": job_id,
            "total_records": len(normalized_records),
            "storage_mode": "db_vector",
            "db_path": str(db_path),
            "vector_store_path": str(vector_dir),
            "requires_embedding": True,
            "indexes": ["domain", "subdomain", "intent", "quality_score", "type"]
        }

        meta_path = meta_dir / f"{refined_domain}.meta.json"
        meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        self.stats["files_written"] = 1
        self.stats["records_stored"] = len(normalized_records)
        self.stats["metadata_created"] = 1

        self.log_step(f"Large dataset: {len(normalized_records)} records stored to {db_dir}")

        return {
            "output_path": str(storage_dir),
            "db_path": str(db_path),
            "vector_store_path": str(vector_dir),
            "metadata_path": str(meta_path),
            "records": len(normalized_records),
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
