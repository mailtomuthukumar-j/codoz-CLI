"""
Packager Agent — Final output and vector ingestion.

Packages validated datasets into requested formats (JSON, CSV, TXT).
Handles ChromaDB ingestion and metadata generation.
"""

import json
import shutil
import sys
import io
from pathlib import Path
from datetime import datetime
from typing import Optional

import sys as _sys
_sys.path.insert(0, str(Path(__file__).parent.parent))
from core.user_config import USER_OUTPUT_DIR

from .base_agent import BaseAgent


def safe_print(text: str) -> None:
    """Print text safely handling encoding issues."""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('utf-8', errors='replace').decode('utf-8'))


class PackagerAgent(BaseAgent):
    """
    Packager Agent — Packages datasets and optionally ingests to vector store.
    
    Outputs:
    - Structured JSON/CSV/TXT files
    - metadata.json with full dataset info
    - config.json copy
    - Optional ChromaDB ingestion
    """

    def run(self, validated: dict, config: dict, job_id: str, domain: str) -> str:
        """
        Package validated dataset into output files.
        
        Args:
            validated: Validated dataset dictionary with records and report
            config: Full job configuration
            job_id: Job identifier
            domain: Domain name
            
        Returns:
            Path to output directory
        """
        config["domain"] = domain
        return self.package(validated, config, job_id)

    def package(self, validated: dict, config: dict, job_id: str) -> str:
        """
        Package dataset into output directory.
        
        Args:
            validated: Dictionary with records, report, and score
            config: Full configuration dictionary
            job_id: Job identifier
            
        Returns:
            Path to output directory
        """
        self.emit("agent:started", {"agent": "packager"})
        
        records = validated["records"]
        report = validated["report"]
        domain = config.get("domain", "unknown")
        size = len(records)
        fmt = config.get("format", "JSON")
        
        self.log_step(f"Packaging {size} records in {fmt} format...")
        
        original_job_id = config.get("originalJobId", job_id)
        out_dir = USER_OUTPUT_DIR / f"{domain}_{size}_{original_job_id[:8]}"
        out_dir.mkdir(parents=True, exist_ok=True)
        
        structured = self._structure(records, domain, config)
        
        formats = ["JSON", "CSV", "TXT"] if fmt == "ALL" else [fmt]
        saved_files = []
        
        for file_format in formats:
            path = self._save(structured, file_format, domain, size, out_dir)
            if path:
                saved_files.append(str(path).replace("\\", "/"))
        
        meta = {
            "job_id": original_job_id,
            "dataset_name": f"{domain}_{size}",
            "domain": domain,
            "format": fmt,
            "total_records": size,
            "files": [f.replace("\\", "/") for f in saved_files],
            "categories": report.get("category_distribution", {}),
            "quality_report": report,
            "overall_score": validated["score"],
            "include_sources": config.get("includeSources", False),
            "generated_at": datetime.utcnow().isoformat(),
            "codoz_version": "2.0.0-agentic",
            "agents_used": [
                "planner", "discovery", "scraper",
                "cleaner", "classifier", "validator", "packager"
            ],
            "usage_hint": "AI-ready dataset. Load into ChromaDB or use directly for RAG fine-tuning."
        }
        
        meta_path = out_dir / "metadata.json"
        meta_path.write_text(json.dumps(meta, indent=2))
        
        config_src = Path("config.json")
        if config_src.exists():
            shutil.copy(str(config_src), str(out_dir / "config.json"))
        
        if config.get("vectorStore"):
            self._ingest_vector_store(structured, domain, original_job_id)
        
        self._print_summary(meta, str(out_dir).replace("\\", "/"))
        
        self.emit("packager:completed", {
            "domain": domain,
            "output_dir": str(out_dir).replace("\\", "/"),
            "files": len(saved_files)
        })
        self.emit("job:completed", {
            "job_id": job_id,
            "domain": domain,
            "records": size,
            "quality_score": validated["score"]
        })
        self.emit("agent:completed", {
            "agent": "packager",
            "output": str(out_dir)
        })
        
        return str(out_dir)

    def _structure(self, records: list[dict], domain: str, config: dict) -> list[dict]:
        """
        Convert cleaned records to final structured schema.
        
        Args:
            records: List of cleaned record dictionaries
            domain: Domain name
            config: Configuration dictionary
            
        Returns:
            List of structured records
        """
        result = []
        
        for i, r in enumerate(records, 1):
            text = r.get("text", "")
            first_words = " ".join(text.split()[:5]).title()
            
            record = {
                "id": i,
                "topic": first_words if first_words else f"{domain.title()} Record {i}",
                "content": text,
                "category": r.get("category", "general"),
                "confidence": r.get("confidence", 1.0),
                "quality": r.get("quality_score", 0.5),
                "domain": domain,
                "char_count": len(text),
                "word_count": len(text.split()),
            }
            
            if config.get("includeSources"):
                record["source"] = r.get("source", "")
            
            result.append(record)
        
        return result

    def _save(
        self,
        records: list[dict],
        file_format: str,
        domain: str,
        size: int,
        out_dir: Path
    ) -> Optional[Path]:
        """
        Save records in specified format.
        
        Args:
            records: Structured records
            file_format: Format (JSON, CSV, TXT)
            domain: Domain name
            size: Number of records
            out_dir: Output directory
            
        Returns:
            Path to saved file or None on failure
        """
        filename = f"{domain}_{size}.{file_format.lower()}"
        filepath = out_dir / filename
        
        try:
            if file_format == "JSON":
                return self._save_json(records, filepath)
            elif file_format == "CSV":
                return self._save_csv(records, filepath)
            elif file_format == "TXT":
                return self._save_txt(records, filepath)
            else:
                self.log_step(f"Unknown format: {file_format}", level="warning")
                return None
        except Exception as e:
            self.log_step(f"Failed to save {file_format}: {e}", level="error")
            return None

    def _save_json(self, records: list[dict], filepath: Path) -> Path:
        """Save records as JSON."""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
        self.log_step(f"Saved JSON: {filepath}")
        return filepath

    def _save_csv(self, records: list[dict], filepath: Path) -> Optional[Path]:
        """Save records as CSV."""
        try:
            import pandas as pd
        except ImportError:
            self.log_step("pandas not installed, CSV export skipped", level="warning")
            return None
        
        df = pd.DataFrame(records)
        df.to_csv(filepath, index=False, encoding="utf-8")
        self.log_step(f"Saved CSV: {filepath}")
        return filepath

    def _save_txt(self, records: list[dict], filepath: Path) -> Path:
        """Save records as plain text."""
        lines = []
        
        for i, r in enumerate(records, 1):
            lines.append(f"[{i}] {r.get('topic', 'Untitled')}")
            lines.append(f"Category: {r.get('category', 'general')}")
            lines.append(f"Quality: {r.get('quality', 0):.2f}")
            if "source" in r:
                lines.append(f"Source: {r['source']}")
            lines.append("")
            lines.append(r.get("content", ""))
            lines.append("")
            lines.append("-" * 80)
            lines.append("")
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        
        self.log_step(f"Saved TXT: {filepath}")
        return filepath

    def _ingest_vector_store(self, records: list[dict], domain: str, job_id: str) -> None:
        """
        Ingest records into ChromaDB.
        
        Args:
            records: Structured records
            domain: Domain name
            job_id: Job identifier
        """
        try:
            collection_name = f"codoz_{domain.lower()}"
            result = self.use_tool(
                "vector_store",
                records=records,
                collection_name=collection_name,
                job_id=job_id
            )
            self.log_step(
                f"Ingested {len(records)} records into ChromaDB "
                f"(collection: {collection_name})"
            )
        except Exception as e:
            self.log_step(f"Vector store ingestion failed: {e}", level="warning")

    def _print_summary(self, meta: dict, out_dir: str) -> None:
        """
        Print formatted summary table.
        
        Args:
            meta: Metadata dictionary
            out_dir: Output directory path
        """
        safe_print("")
        safe_print(f"  Dataset: {meta['dataset_name']}")
        safe_print(f"  Domain: {meta['domain']}")
        safe_print(f"  Records: {meta['total_records']}")
        safe_print(f"  Quality Score: {meta['overall_score']}/100")
        safe_print(f"  Categories: {len(meta.get('categories', {}))}")
        safe_print(f"  Output: {out_dir}")
        safe_print(f"  Files: {', '.join(Path(f).name for f in meta['files'])}")
        safe_print("")
