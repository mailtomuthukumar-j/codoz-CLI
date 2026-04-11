"""
Packager Agent — Final dataset packaging with AI-ready schema.

Output schema:
{
  "id": "unique_id",
  "domain": "medical",
  "type": "drug_info",
  "title": "Clean Semantic Title",
  "content": "Clean, rewritten, human-readable explanation",
  "keywords": ["keyword1", "keyword2"],
  "source": "original_url",
  "language": "en",
  "quality_score": 92,
  "clean": true
}
"""

import json
import uuid
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from .base_agent import BaseAgent


class PackagerAgent(BaseAgent):
    """Packages datasets with strict AI-ready knowledge schema."""

    def run(self, validated: dict, config: dict, job_id: str, domain: str) -> dict:
        config["domain"] = domain
        return self.package(validated, config, job_id)

    def package(self, validated: dict, config: dict, job_id: str) -> dict:
        records = validated.get("records", [])
        domain = config.get("domain", "unknown")

        dataset_dir = Path.cwd() / "dataset"
        dataset_dir.mkdir(parents=True, exist_ok=True)

        structured = self._structure_records(records, domain)
        output_path = dataset_dir / f"{domain}.json"

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(structured, f, indent=2, ensure_ascii=False)

        result = {
            "output_path": str(output_path),
            "records": len(structured),
            "domain": domain,
            "quality_score": validated.get("score", 0)
        }

        self.emit("packager:completed", {
            "domain": domain,
            "output": str(output_path),
            "records": len(structured)
        })

        return result

    def _structure_records(self, records: list[dict], domain: str) -> list[dict]:
        result = []

        for i, r in enumerate(records):
            title = r.get("title", r.get("explanation", "").split(".")[0])
            if not title:
                title = f"{domain.title()} Knowledge Item {i + 1}"

            content = r.get("explanation", r.get("text", ""))
            if not content:
                content = r.get("text", "")

            keywords = r.get("keywords", [])
            if not keywords:
                keywords = self._extract_keywords(content)

            quality_raw = r.get("quality_score", 0.5)
            quality_score = int(quality_raw * 100) if quality_raw <= 1 else int(quality_raw)

            category = r.get("category", r.get("type", "information"))

            record = {
                "id": str(uuid.uuid4())[:8],
                "domain": domain,
                "type": category,
                "title": title.strip()[:100],
                "content": content.strip(),
                "keywords": keywords[:10],
                "source": r.get("source", ""),
                "language": "en",
                "quality_score": quality_score,
                "clean": True
            }

            result.append(record)

        return result

    def _extract_keywords(self, text: str) -> list:
        import re
        text_lower = text.lower()
        words = re.findall(r'\b[a-z]{4,}\b', text_lower)

        stop_words = {
            'that', 'this', 'with', 'from', 'have', 'been', 'were', 'their',
            'which', 'will', 'would', 'could', 'should', 'about', 'into',
            'over', 'these', 'those', 'there', 'where', 'when', 'what',
            'while', 'who', 'whom', 'more', 'than', 'then', 'also', 'only',
            'such', 'some', 'other', 'most', 'very', 'just', 'even', 'still'
        }

        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [word for word, _ in sorted_words[:10]]
