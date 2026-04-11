"""
Cleaner Agent — Strict AI dataset cleaning and quality scoring.

Cleaning Rules:
1. Title: Remove noise, limit 120 chars
2. Content: Remove duplicates, nav, fix encoding
3. Quality Score: cleanliness(30%) + relevance(30%) + uniqueness(20%) + structure(20%)
4. Junk < 50, Good 70-85, High 85-100
"""

import re
from typing import Optional, Set

from .base_agent import BaseAgent


class CleanerAgent(BaseAgent):
    """
    Cleaner Agent — High-quality dataset cleaning with strict rules.
    """

    MARKETING_NOISE = [
        'view more', 'click here', 'read more', 'learn more',
        'sign up', 'subscribe now', 'get started', 'shop now',
        'buy now', 'add to cart', 'checkout', 'free shipping',
        'limited time', 'offer ends', 'dont miss', 'act now'
    ]

    NAV_PATTERNS = [
        r'^(home|about|contact|blog|products|services|shop|menu|cart|account)',
        r'^(login|register|signup|sign\s+in|log\s+in)',
        r'^\s*(©|®|™)\s*\d{4}',
        r'^\s*(previous|next)\s+(article|post|page)',
        r'^\s*(share|like|follow)\s+(on\s+)?(facebook|twitter|instagram)',
    ]

    STOPWORDS = {
        'the', 'and', 'is', 'in', 'to', 'of', 'a', 'for', 'on', 'with',
        'by', 'at', 'from', 'or', 'an', 'as', 'are', 'was', 'be', 'this',
        'that', 'it', 'not', 'have', 'has', 'had', 'but', 'will', 'can',
        'your', 'you', 'all', 'may', 'more', 'been', 'than', 'they', 'which'
    }

    def run(self, raw_items: list[dict]) -> list[dict]:
        return self.clean(raw_items)

    def clean(self, raw_items: list[dict], min_quality: float = 0.5) -> list[dict]:
        self.emit("agent:started", {"agent": "cleaner"})
        self.log_step(f"Cleaning {len(raw_items)} raw items...")

        cleaned = []
        seen_content: Set[str] = set()
        seen_title: Set[str] = set()
        
        stats = {"noise": 0, "dup": 0, "short": 0, "low_quality": 0}

        for i, item in enumerate(raw_items):
            raw_text = item.get("text", "")
            if not raw_text or len(raw_text) < 50:
                stats["short"] += 1
                continue

            if self._is_noise(raw_text):
                stats["noise"] += 1
                continue

            cleaned_text = self._clean_content(raw_text)

            if self._is_duplicate(cleaned_text, seen_content):
                stats["dup"] += 1
                continue

            if len(cleaned_text) < 80:
                stats["short"] += 1
                continue

            seen_content.add(cleaned_text[:150].lower())

            quality = self._calculate_quality(cleaned_text, item)

            if quality < min_quality:
                stats["low_quality"] += 1
                continue

            cleaned.append({
                "text": cleaned_text,
                "source": item.get("source", ""),
                "quality_score": round(quality, 3)
            })

            if (i + 1) % 200 == 0:
                self.log_step(f"Cleaned: {i + 1}/{len(raw_items)} items")

        cleaned.sort(key=lambda x: x["quality_score"], reverse=True)

        avg_quality = sum(r["quality_score"] for r in cleaned) / max(len(cleaned), 1)

        self.log_step(
            f"Cleaning: {len(raw_items)} -> {len(cleaned)} clean "
            f"(avg: {avg_quality:.3f}, filtered: {sum(stats.values())})"
        )

        self.emit("cleaning:completed", {
            "input": len(raw_items),
            "output": len(cleaned),
            "stats": stats,
            "avg_quality": round(avg_quality, 3)
        })

        return cleaned

    def _is_noise(self, text: str) -> bool:
        text_lower = text.lower().strip()

        for noise in self.MARKETING_NOISE:
            if text_lower.startswith(noise):
                return True

        for pattern in self.NAV_PATTERNS:
            if re.match(pattern, text_lower):
                return True

        words = text.split()
        if len(words) > 2:
            all_caps = sum(1 for w in words if w.isupper() and len(w) > 2)
            if all_caps / len(words) > 0.6 and len(words) < 30:
                return True

        return False

    def _clean_content(self, text: str) -> str:
        text = re.sub(r'<[^>]+>', ' ', text)
        
        text = re.sub(r'\s+', ' ', text)

        text = re.sub(r'\.{3,}', '.', text)
        text = re.sub(r',{2,}', ',', text)
        text = re.sub(r'\s+([.,!?;:])', r'\1', text)

        text = re.sub(r'[\u2018\u2019]', "'", text)
        text = re.sub(r'[\u201c\u201d]', '"', text)
        text = re.sub(r'[\u2013\u2014]', '-', text)
        text = re.sub(r'[\u00c2\u00a0]', ' ', text)
        text = re.sub(r'[ÂÃ]+', 'A', text)

        text = re.sub(r'\([^)]*(click|buy|shop|offer|sale)[^)]*\)', '', text, flags=re.IGNORECASE)

        text = re.sub(r'\n{3,}', '\n\n', text)

        text = text.strip()

        return text

    def _is_duplicate(self, text: str, seen: Set[str]) -> bool:
        fingerprint = text[:150].lower().strip()
        return fingerprint in seen

    def _calculate_quality(self, text: str, item: dict) -> float:
        words = text.split()
        if len(words) < 10:
            return 0.0

        length = len(text)

        if 200 <= length <= 800:
            length_score = 1.0
        elif 100 <= length < 200:
            length_score = 0.8
        elif 800 < length <= 1500:
            length_score = 0.85
        else:
            length_score = max(0.4, 1.0 - abs(length - 500) / 1000)

        unique_words = set(w.lower() for w in words)
        uniqueness_score = len(unique_words) / len(words)

        structure_score = 0.5
        if text[0].isupper():
            structure_score += 0.15
        if text.endswith(('.', '!', '?')):
            structure_score += 0.15
        
        has_sentences = text.count('.') + text.count('!') + text.count('?')
        if has_sentences >= 3:
            structure_score += 0.2
        elif has_sentences >= 1:
            structure_score += 0.1

        quality_score = 0.5
        if len(words) >= 50:
            quality_score += 0.3
        if uniqueness_score > 0.5:
            quality_score += 0.2
        
        penalized_text = text.lower()
        noise_count = sum(1 for noise in self.MARKETING_NOISE if noise in penalized_text)
        if noise_count > 0:
            quality_score -= noise_count * 0.15

        cleanliness = length_score * 0.3
        relevance = quality_score * 0.3
        uniqueness = uniqueness_score * 0.2
        structure = structure_score * 0.2

        final_score = cleanliness + relevance + uniqueness + structure

        return max(0.0, min(1.0, final_score))
