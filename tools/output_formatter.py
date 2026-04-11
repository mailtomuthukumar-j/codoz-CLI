"""
Output Formatter — Multi-format dataset export.

SUPPORTED FORMATS:
- JSON: Full nested structure for ML models
- JSONL: One record per line for streaming
- CSV: Tabular format for analysis tools

ML TRAINING FORMAT:
{
  "id": "uuid",
  "domain": "medical",
  "intent": "diabetes_management",
  "input": "What is diabetes diet control?",
  "output": "Diabetes diet management involves...",
  "type": "training_sample",
  "quality_score": 92
}
"""

import csv
import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime


class OutputFormatter:
    """
    Multi-format output formatter for ML training data.
    """

    SUPPORTED_FORMATS = ["json", "jsonl", "csv"]

    def __init__(self, format: str = "json"):
        self.format = format.lower()
        if self.format not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format: {format}. Use: {self.SUPPORTED_FORMATS}")

    def format_records(self, records: List[dict], domain: str, intent: str) -> List[dict]:
        """Convert raw records to ML training format."""
        training_records = []

        for record in records:
            training_record = self._to_training_format(record, domain, intent)
            training_records.append(training_record)

        return training_records

    def _to_training_format(self, record: dict, domain: str, intent: str) -> dict:
        """Convert record to ML training sample format."""
        content = record.get("explanation", record.get("content", record.get("text", "")))
        title = record.get("title", "")

        instruction = self._generate_instruction(domain, intent, record)
        output_text = self._clean_content(content)

        return {
            "id": record.get("id", ""),
            "domain": domain,
            "intent": intent,
            "input": instruction,
            "output": output_text,
            "type": record.get("type", record.get("category", "training_sample")),
            "quality_score": record.get("quality_score", 80),
            "source": record.get("source", ""),
            "language": record.get("language", "en")
        }

    def _generate_instruction(self, domain: str, intent: str, record: dict) -> str:
        """Generate training instruction based on domain and intent."""
        record_type = record.get("type", "information")

        templates = {
            "diabetes_management": "Explain diabetes management including blood glucose monitoring, insulin usage, and lifestyle modifications.",
            "cardiovascular_health": "Describe cardiovascular health parameters, risk factors, and clinical interventions.",
            "programming_development": "Explain programming concepts, implementation patterns, and best practices.",
            "ai_ml_implementation": "Describe AI and machine learning methodologies and practical applications.",
            "financial_analysis": "Explain financial analysis methods, investment strategies, and risk assessment.",
            "medical": f"Provide factual medical information about {intent}.",
            "technology": f"Explain {intent} concepts and implementation.",
            "finance": f"Describe {intent} principles and practices.",
            "general": f"Provide detailed information about {intent}."
        }

        return templates.get(intent, templates.get(domain, f"Explain {intent} in detail."))

    def _clean_content(self, content: str) -> str:
        """Clean content for training format."""
        content = content.strip()
        content = " ".join(content.split())
        if content and not content[-1] in ".!?":
            content += "."
        return content

    def save(self, records: List[dict], output_path: str) -> dict:
        """Save records in the specified format."""
        path = Path(output_path)

        if self.format == "json":
            return self._save_json(records, path)
        elif self.format == "jsonl":
            return self._save_jsonl(records, path)
        elif self.format == "csv":
            return self._save_csv(records, path)

    def _save_json(self, records: List[dict], path: Path) -> dict:
        """Save as JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)

        return {
            "format": "json",
            "path": str(path),
            "records": len(records),
            "size_bytes": path.stat().st_size
        }

    def _save_jsonl(self, records: List[dict], path: Path) -> dict:
        """Save as JSONL (one record per line)."""
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return {
            "format": "jsonl",
            "path": str(path),
            "records": len(records),
            "size_bytes": path.stat().st_size
        }

    def _save_csv(self, records: List[dict], path: Path) -> dict:
        """Save as CSV."""
        path.parent.mkdir(parents=True, exist_ok=True)

        if not records:
            return {"format": "csv", "path": str(path), "records": 0}

        fieldnames = ["id", "domain", "intent", "input", "output", "type", "quality_score", "source", "language"]

        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for record in records:
                row = {k: record.get(k, "") for k in fieldnames}
                writer.writerow(row)

        return {
            "format": "csv",
            "path": str(path),
            "records": len(records),
            "size_bytes": path.stat().st_size
        }

    @staticmethod
    def get_supported_formats() -> List[str]:
        """Return list of supported formats."""
        return OutputFormatter.SUPPORTED_FORMATS


def export_dataset(records: List[dict], output_dir: str, domain: str, formats: List[str] = None) -> dict:
    """
    Export dataset in multiple formats.

    Args:
        records: List of training records
        output_dir: Output directory
        domain: Domain name for filenames
        formats: List of formats to export (default: all)

    Returns:
        Dict with export results for each format
    """
    if formats is None:
        formats = OutputFormatter.SUPPORTED_FORMATS

    results = {}
    base_path = Path(output_dir) / domain

    for fmt in formats:
        try:
            formatter = OutputFormatter(fmt)
            training_records = formatter.format_records(records, domain, records[0].get("intent", domain) if records else domain)

            output_path = f"{base_path}.{fmt}"
            result = formatter.save(training_records, output_path)
            results[fmt] = result
        except Exception as e:
            results[fmt] = {"error": str(e)}

    return results
