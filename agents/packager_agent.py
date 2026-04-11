"""
Packager Agent — AI-ready dataset output with STRICT schema.

Output Schema (STRICT):
{
  "id": "8-char-uuid",
  "domain": "string",
  "type": "category",
  "title": "max 120 chars, clean",
  "content": "clean text",
  "keywords": ["8-15 terms"],
  "source": "url",
  "language": "en",
  "quality_score": 0-100,
  "clean": true
}
"""

import json
import uuid
import sys
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from .base_agent import BaseAgent


class PackagerAgent(BaseAgent):
    """
    Packager Agent — Strict AI-ready dataset packaging.
    """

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

        for r in records:
            title = self._clean_title(r.get("title", r.get("explanation", "").split(".")[0]))
            content = r.get("explanation", r.get("text", ""))
            keywords = r.get("keywords", [])
            
            if not keywords or len(keywords) < 5:
                keywords = self._extract_keywords(content, domain)
            
            quality_raw = r.get("quality_score", 0.5)
            quality_score = int(quality_raw * 100) if quality_raw <= 1 else int(quality_raw)

            category = r.get("category", r.get("type", "information"))

            record = {
                "id": self._generate_id(r),
                "domain": domain,
                "type": category,
                "title": title,
                "content": content,
                "keywords": keywords[:12],
                "source": r.get("source", ""),
                "language": "en",
                "quality_score": quality_score,
                "clean": True
            }

            result.append(record)

        return result

    def _generate_id(self, record: dict) -> str:
        existing_id = record.get("id")
        if existing_id and len(str(existing_id)) >= 6:
            return str(existing_id)[:8]
        return str(uuid.uuid4())[:8]

    def _clean_title(self, title: str) -> str:
        if not title:
            return "Untitled"

        title = re.sub(r'^["\'\(\[\s]+|["\'\)\]\s]+$', '', title.strip())

        title = re.sub(r'\s+', ' ', title)

        words = title.split()
        cleaned_words = []
        prev = ""
        for word in words:
            if word.lower() != prev.lower():
                cleaned_words.append(word)
                prev = word
        title = ' '.join(cleaned_words)

        if len(title) > 120:
            title = title[:117].rsplit(' ', 1)[0] + "..."

        if title and title[0].islower():
            title = title[0].upper() + title[1:]

        return title if title else "Untitled"

    def _extract_keywords(self, text: str, domain: str) -> list:
        text_lower = text.lower()
        words = re.findall(r'\b[a-z]{4,}\b', text_lower)

        word_freq = {}
        for word in words:
            if word not in self.STOPWORDS and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        keywords = [word for word, _ in sorted_words[:15]]
        
        return keywords if keywords else ["knowledge"]
