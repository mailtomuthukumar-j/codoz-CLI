"""
Cleaner Agent — Data cleaning with quality scoring.

Applies cleaning operations and computes quality scores for each record.
Records below minimum quality threshold are filtered out.
"""

from typing import Optional

from .base_agent import BaseAgent


class CleanerAgent(BaseAgent):
    """
    Cleaner Agent — Cleans raw records and assigns quality scores.
    
    Applies:
    - Text cleaning (HTML removal, whitespace normalization)
    - Deduplication
    - Quality scoring (length, diversity, boilerplate detection)
    """

    def run(self, raw_items: list[dict]) -> list[dict]:
        """
        Clean raw records and attach quality scores.
        
        Args:
            raw_items: List of raw record dictionaries
            
        Returns:
            List of cleaned records sorted by quality score
        """
        return self.clean(raw_items)

    def clean(self, raw_items: list[dict], min_quality: float = 0.2) -> list[dict]:
        """
        Clean raw records and compute quality scores.
        
        Args:
            raw_items: List of raw record dictionaries
            min_quality: Minimum quality threshold (default 0.2)
            
        Returns:
            List of cleaned records sorted by quality descending
        """
        self.emit("agent:started", {"agent": "cleaner"})
        self.log_step(f"Cleaning {len(raw_items)} raw items...")
        
        cleaned = []
        seen = set()
        boilerplate_count = 0
        
        for i, item in enumerate(raw_items):
            raw_text = item.get("text", "")
            
            if not raw_text or len(raw_text) < 20:
                continue
            
            text = self.use_tool("text_cleaner", text=raw_text, operation="full_clean")
            
            if not text or len(text) < 30:
                continue
            
            fingerprint = text[:100].lower().strip()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            
            score = self._score(text)
            
            if score < min_quality:
                boilerplate_count += 1
                continue
            
            cleaned.append({
                "text": text,
                "source": item.get("source", ""),
                "quality_score": round(score, 3)
            })
            
            if (i + 1) % 500 == 0:
                self.log_step(f"Cleaned: {i + 1}/{len(raw_items)} items")
        
        cleaned.sort(key=lambda x: x["quality_score"], reverse=True)
        
        avg_quality = sum(r["quality_score"] for r in cleaned) / max(len(cleaned), 1)
        
        self.log_step(
            f"Cleaning complete: {len(raw_items)} raw → {len(cleaned)} clean "
            f"(avg quality: {avg_quality:.3f}, filtered: {boilerplate_count})"
        )
        
        self.emit("cleaning:completed", {
            "input": len(raw_items),
            "output": len(cleaned),
            "avg_quality": round(avg_quality, 3),
            "filtered": boilerplate_count
        })
        self.emit("agent:completed", {"agent": "cleaner", "records": len(cleaned)})
        
        return cleaned

    def _score(self, text: str) -> float:
        """
        Compute quality score (0.0-1.0) for a text chunk.
        
        Scoring factors:
        - Length: ideal 100-800 chars
        - Vocabulary diversity: unique_words / total_words
        - Boilerplate penalty: presence of common boilerplate phrases
        
        Args:
            text: Text to score
            
        Returns:
            Quality score between 0.0 and 1.0
        """
        if not text:
            return 0.0
        
        words = text.split()
        if len(words) < 8:
            return 0.0
        
        length = len(text)
        
        if length < 50:
            length_score = length / 50 * 0.3
        elif length > 2000:
            length_score = max(0.3, 1.0 - (length - 2000) / 2000)
        else:
            length_score = 0.7 + min(0.3, (length - 50) / 1500)
        
        unique_words = len(set(w.lower() for w in words))
        total_words = len(words)
        diversity_score = unique_words / total_words
        
        if total_words < 20:
            diversity_score *= 0.8
        
        boilerplate_phrases = [
            "click here",
            "privacy policy",
            "all rights reserved",
            "cookie policy",
            "subscribe now",
            "sign up for",
            "log in to",
            "create an account",
            "newsletter signup",
            "follow us on",
            "share this",
            "like us on facebook",
            "follow us on twitter",
        ]
        
        text_lower = text.lower()
        penalty = 0.0
        for phrase in boilerplate_phrases:
            if phrase in text_lower:
                penalty += 0.12
        
        score = (length_score * 0.4 + diversity_score * 0.6) - penalty
        
        return max(0.0, min(1.0, score))

    def analyze_distribution(self, records: list[dict]) -> dict:
        """
        Analyze quality distribution of cleaned records.
        
        Args:
            records: List of cleaned records
            
        Returns:
            Distribution analysis dictionary
        """
        if not records:
            return {"total": 0}
        
        scores = [r["quality_score"] for r in records]
        
        return {
            "total": len(records),
            "min": min(scores),
            "max": max(scores),
            "avg": sum(scores) / len(scores),
            "high_quality": sum(1 for s in scores if s >= 0.7),
            "medium_quality": sum(1 for s in scores if 0.4 <= s < 0.7),
            "low_quality": sum(1 for s in scores if s < 0.4),
        }
