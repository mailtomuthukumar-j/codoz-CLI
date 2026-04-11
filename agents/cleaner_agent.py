"""
Cleaner Agent — Intelligent noise removal and content extraction.

Filters out:
- Navigation/menu text
- Drug lists (raw listings)
- UI components
- Broken encoding
- Keyword spam

Extracts:
- Meaningful paragraphs
- Clean sentences
- Structured content
"""

import re
from typing import Optional

from .base_agent import BaseAgent


class CleanerAgent(BaseAgent):
    """
    Cleaner Agent — Advanced content cleaning with noise removal.
    """

    NOISE_PATTERNS = [
        r'^click\s+here',
        r'^sign\s+up',
        r'^log\s+in',
        r'^create\s+account',
        r'^subscribe\s+now',
        r'^follow\s+us',
        r'^share\s+this',
        r'^privacy\s+policy',
        r'^terms\s+of\s+service',
        r'^cookie\s+policy',
        r'^all\s+rights\s+reserved',
        r'^copyright\s+\d{4}',
        r'^top\s+(searched|popular|rated)',
        r'^related\s+(searches|articles)',
        r'^advertisement',
        r'^sponsored\s+content',
        r'^newsletter\s+signup',
        r'^download\s+our\s+app',
    ]

    DRUG_LIST_PATTERNS = [
        r'^([a-z]+\s+){5,}$',
        r'^[A-Z][a-z]+\s+[A-Z][a-z]+\s+[A-Z][a-z]+(\s+[A-Z][a-z]+){3,}$',
        r'(acetaminophen|ibuprofen|aspirin|naproxen)\s+[a-z]+\s+(acetaminophen|ibuprofen|aspirin|naproxen)',
        r'^(drug\s+name|medication\s+list|prescription\s+names?)',
    ]

    MENU_NAV_PATTERNS = [
        r'^(home|about|contact|blog|products|services|shop|cart|account|menu)',
        r'^(login|register|signup|sign\s+up|log\s+in)',
        r'^\s*(©|®|™)\s*\d{4}',
        r'^\s*share\s+(on\s+)?(facebook|twitter|instagram|linkedin)',
        r'^\s*(previous|next)\s+(article|post|page)',
    ]

    def run(self, raw_items: list[dict]) -> list[dict]:
        return self.clean(raw_items)

    def clean(self, raw_items: list[dict], min_quality: float = 0.3) -> list[dict]:
        self.emit("agent:started", {"agent": "cleaner"})
        self.log_step(f"Cleaning {len(raw_items)} raw items...")

        cleaned = []
        seen = set()
        filtered_noise = 0
        filtered_dup = 0
        filtered_short = 0

        for i, item in enumerate(raw_items):
            raw_text = item.get("text", "")

            if not raw_text or len(raw_text) < 30:
                filtered_short += 1
                continue

            if self._is_noise(raw_text):
                filtered_noise += 1
                continue

            cleaned_text = self._clean_text(raw_text)

            if not cleaned_text or len(cleaned_text) < 50:
                filtered_short += 1
                continue

            if self._is_meaningful_content(cleaned_text):
                fingerprint = cleaned_text[:100].lower().strip()
                if fingerprint not in seen:
                    seen.add(fingerprint)
                    
                    score = self._score(cleaned_text)
                    
                    if score >= min_quality:
                        cleaned.append({
                            "text": cleaned_text,
                            "source": item.get("source", ""),
                            "quality_score": round(score, 3)
                        })
                    else:
                        filtered_noise += 1
                else:
                    filtered_dup += 1

            if (i + 1) % 500 == 0:
                self.log_step(f"Cleaned: {i + 1}/{len(raw_items)} items")

        cleaned.sort(key=lambda x: x["quality_score"], reverse=True)

        avg_quality = sum(r["quality_score"] for r in cleaned) / max(len(cleaned), 1)

        self.log_step(
            f"Cleaning complete: {len(raw_items)} raw -> {len(cleaned)} clean "
            f"(avg quality: {avg_quality:.3f}, filtered: {filtered_noise + filtered_dup})"
        )

        self.emit("cleaning:completed", {
            "input": len(raw_items),
            "output": len(cleaned),
            "filtered_noise": filtered_noise,
            "filtered_duplicates": filtered_dup,
            "avg_quality": round(avg_quality, 3)
        })

        return cleaned

    def _is_noise(self, text: str) -> bool:
        text_lower = text.lower().strip()
        
        if len(text_lower) < 30:
            return True

        for pattern in self.NOISE_PATTERNS:
            if re.match(pattern, text_lower, re.IGNORECASE):
                return True

        words = text.split()
        if len(words) > 2:
            all_caps_words = sum(1 for w in words if w.isupper() and len(w) > 2)
            if all_caps_words / len(words) > 0.5 and len(words) < 20:
                return True

        drug_pattern_text = ' '.join(words[:10]).lower()
        for pattern in self.DRUG_LIST_PATTERNS:
            if re.match(pattern, drug_pattern_text):
                return True

        for pattern in self.MENU_NAV_PATTERNS:
            if re.match(pattern, text_lower):
                return True

        return False

    def _clean_text(self, text: str) -> str:
        text = re.sub(r'<[^>]+>', ' ', text)
        
        text = re.sub(r'\s+', ' ', text)
        
        text = re.sub(r'[^\w\s\.,!?;:\'\"()-]', ' ', text)
        
        text = re.sub(r'\.{2,}', '.', text)
        text = re.sub(r',{2,}', ',', text)
        text = re.sub(r'\s+([.,!?;:])', r'\1', text)
        
        text = re.sub(r'[\u2018\u2019]', "'", text)
        text = re.sub(r'[\u201c\u201d]', '"', text)
        text = re.sub(r'[\u2013\u2014]', '-', text)
        
        text = re.sub(r'\([^)]*\b(es|ing|ed|ly)\b[^)]*\)', '', text)
        
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        text = text.strip()
        
        return text

    def _is_meaningful_content(self, text: str) -> bool:
        words = text.split()
        
        if len(words) < 10:
            return False

        sentence_count = text.count('.') + text.count('!') + text.count('?')
        if sentence_count < 2 and len(words) < 20:
            return False

        word_set = set(w.lower() for w in words)
        unique_ratio = len(word_set) / len(words)
        if unique_ratio < 0.3:
            return False

        return True

    def _score(self, text: str) -> float:
        if not text:
            return 0.0

        words = text.split()
        if len(words) < 8:
            return 0.0

        length = len(text)
        
        if 100 <= length <= 1000:
            length_score = 0.8
        elif 50 <= length < 100 or 1000 < length <= 2000:
            length_score = 0.6
        elif length < 50:
            length_score = length / 50 * 0.4
        else:
            length_score = max(0.3, 0.6 - (length - 2000) / 5000)

        unique_words = len(set(w.lower() for w in words))
        diversity_score = unique_words / len(words)

        structure_score = 0.5
        if text[0].isupper():
            structure_score += 0.2
        if text.endswith(('.', '!', '?')):
            structure_score += 0.15
        if any(text.lower().startswith(prefix) for prefix in ['the ', 'a ', 'an ', 'in ', 'this ', 'it ', 'is ']):
            structure_score += 0.15

        score = (length_score * 0.3 + diversity_score * 0.35 + structure_score * 0.35)

        return max(0.0, min(1.0, score))
