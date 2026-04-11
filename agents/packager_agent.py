"""
Packager Agent — Final dataset packaging with AI-ready schema.
"""

import json
import re
import uuid
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from .base_agent import BaseAgent


class PackagerAgent(BaseAgent):
    """Packages datasets to dataset/ folder with AI-ready schema."""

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
            "domain": domain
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
            text = r.get("text", "")
            
            title = self._extract_title(text)
            
            content = self._normalize_content(text)
            
            keywords = self._extract_keywords(text)
            
            quality = r.get("quality_score", 0.5)
            quality_score = int(quality * 100)
            
            record = {
                "id": str(uuid.uuid4())[:8],
                "domain": domain,
                "type": r.get("category", "general"),
                "title": title,
                "content": content,
                "keywords": keywords,
                "source": r.get("source", ""),
                "language": "en",
                "quality_score": quality_score,
                "clean": True
            }
            
            result.append(record)
        
        return result

    def _extract_title(self, text: str) -> str:
        if not text:
            return "Untitled"
        
        lines = text.strip().split('\n')
        first_line = lines[0].strip() if lines else ""
        
        if len(first_line) < 10:
            words = text.split()[:6]
            first_line = ' '.join(words)
        
        title = re.sub(r'["\'<>{}[\]]', '', first_line)
        title = ' '.join(title.split())
        
        if len(title) > 80:
            title = title[:77] + "..."
        
        return title.title() if title else "Untitled"

    def _normalize_content(self, text: str) -> str:
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)
        text = re.sub(r'[ \t]+\n', '\n', text)
        text = re.sub(r'\n[ \t]+', '\n', text)
        
        text = re.sub(r'[^\x00-\x7F\u0080-\uFFFF]', ' ', text)
        
        text = ' '.join(text.split())
        
        return text.strip()

    def _extract_keywords(self, text: str) -> list:
        text_lower = text.lower()
        
        words = re.findall(r'\b[a-z]{4,}\b', text_lower)
        
        stop_words = {
            'that', 'this', 'with', 'from', 'have', 'been',
            'were', 'their', 'which', 'will', 'would',
            'could', 'should', 'about', 'into', 'over',
            'these', 'those', 'there', 'where', 'when',
            'what', 'where', 'which', 'while', 'who',
            'whom', 'more', 'than', 'then', 'also',
            'only', 'such', 'some', 'other', 'into',
            'most', 'very', 'just', 'even', 'still'
        }
        
        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        keywords = [word for word, _ in sorted_words[:10]]
        
        return keywords if keywords else ["general"]
