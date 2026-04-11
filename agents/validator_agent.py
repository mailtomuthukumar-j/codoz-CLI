"""
Validator Agent — Dataset quality validation with strict scoring.

Quality Score (0-100):
- Cleanliness: 25%
- Relevance to domain: 25%
- Content quality: 20%
- Uniqueness: 15%
- Structure quality: 15%

Thresholds (STRICT - Phase 2):
- 90-100: High Quality (keep)
- 70-89: Good (review, may keep)
- below 70: Reject (do not include in dataset)
"""

from typing import Dict, List, Tuple
import re

from .base_agent import BaseAgent


class ValidatorAgent(BaseAgent):
    """
    Validator Agent — Strict dataset quality validation for production.
    """

    MINIMUM_QUALITY = 70
    KEEP_THRESHOLD = 70
    REVIEW_THRESHOLD = 90

    NOISE_PATTERNS = [
        r'click\s*(here|now|below)',
        r'buy\s*(now|it|today)',
        r'subscribe\s*(now|free|today)',
        r'limited\s*(time|offer)',
        r'special\s*offer',
        r'\d+%?\s*(off|discount)',
        r'order\s*now',
        r'get\s*started',
        r'shop\s*now',
        r'add\s*to\s*cart',
        r'checkout',
        r'sponsored\s*(content|by)',
        r'advertisement',
        r'featured\s*partner',
    ]

    LOW_QUALITY_PATTERNS = [
        r'^please\s+(like|subscribe|follow)',
        r'follow\s*us\s*on',
        r'copyright\s*\d{4}',
        r'all\s*rights\s*reserved',
        r'cookie\s*(policy|notice|consent)',
        r'privacy\s*policy',
        r'terms\s*(of|and)\s*conditions',
        r'last\s*updated\s*:',
        r'was\s*this\s*(helpful|useful)',
        r'\b(loading...|please\s*wait)\b',
    ]

    def run(self, items: list[dict], domain: str, target_size: int, **kwargs) -> dict:
        return self.validate(items, domain, target_size)

    def validate(self, items: list[dict], domain: str, target_size: int) -> dict:
        self.emit("agent:started", {"agent": "validator", "domain": domain})
        self.log_step(f"Validating {len(items)} records (target: {target_size})...")

        validated_records = []
        rejected_records = []

        for item in items:
            record_result = self._validate_record(item, domain)
            if record_result["status"] == "kept":
                validated_records.append(record_result["record"])
            else:
                rejected_records.append(record_result)

        report = self._run_validation(validated_records, rejected_records, domain, target_size)
        overall_score = report["overall_score"]

        self.log_step(f"Validation: quality score {overall_score}/100")
        self.log_step(f"Records: {len(validated_records)} kept, {len(rejected_records)} rejected")

        if report["issues"]:
            for issue in report["issues"]:
                self.log_step(f"  - {issue}", level="warning")

        self.emit("validation:completed", {
            "domain": domain,
            "score": overall_score,
            "kept": len(validated_records),
            "rejected": len(rejected_records)
        })

        return {
            "records": validated_records,
            "rejected": rejected_records,
            "report": report,
            "score": overall_score
        }

    def _validate_record(self, record: dict, domain: str) -> dict:
        content = (record.get("content", "") or record.get("explanation", "") or "").lower()
        title = (record.get("title", "") or "").lower()
        full_text = content + " " + title

        cleanliness = self._score_cleanliness(full_text)
        relevance = self._score_relevance(full_text, domain)
        content_quality = self._score_content_quality(content)
        uniqueness = self._score_uniqueness(record)
        structure = self._score_structure(content)

        overall = (
            cleanliness * 0.25 +
            relevance * 0.25 +
            content_quality * 0.20 +
            uniqueness * 0.15 +
            structure * 0.15
        )

        record["quality_score"] = max(0, min(100, int(overall * 100)))
        record["quality_breakdown"] = {
            "cleanliness": int(cleanliness * 100),
            "relevance": int(relevance * 100),
            "content_quality": int(content_quality * 100),
            "uniqueness": int(uniqueness * 100),
            "structure": int(structure * 100),
        }

        if overall >= 0.9:
            status = "high_quality"
        elif overall >= 0.7:
            status = "good"
        else:
            status = "rejected"

        return {
            "status": "kept" if overall >= 0.7 else "rejected",
            "record": record,
            "reason": "" if overall >= 0.7 else f"quality_below_threshold:{int(overall*100)}"
        }

    def _score_cleanliness(self, text: str) -> float:
        score = 1.0

        for pattern in self.NOISE_PATTERNS:
            if re.search(pattern, text):
                score -= 0.15

        for pattern in self.LOW_QUALITY_PATTERNS:
            if re.search(pattern, text):
                score -= 0.20

        noise_count = len(re.findall(r'[!?]{2,}', text))
        score -= noise_count * 0.05

        caps_words = len(re.findall(r'\b[A-Z]{4,}\b', text))
        if caps_words > 10:
            score -= 0.10

        return max(0.0, min(1.0, score))

    def _score_relevance(self, text: str, domain: str) -> float:
        domain_keywords = {
            "medical": ["treatment", "patient", "diagnosis", "symptom", "medication", "health", "disease", "doctor"],
            "finance": ["investment", "stock", "market", "financial", "trading", "portfolio", "asset", "risk"],
            "technology": ["software", "programming", "code", "system", "data", "algorithm", "api", "database"],
            "education": ["learning", "teaching", "student", "course", "curriculum", "academic", "study", "education"],
            "science": ["research", "experiment", "hypothesis", "theory", "scientific", "data", "analysis", "study"],
            "food": ["nutrition", "recipe", "ingredient", "diet", "health", "cooking", "calorie", "meal"],
            "sports": ["athlete", "training", "fitness", "game", "performance", "tournament", "league", "team"],
        }

        keywords = domain_keywords.get(domain.lower(), [])
        if not keywords:
            return 0.7

        matches = sum(1 for kw in keywords if kw in text)
        return min(1.0, 0.5 + (matches * 0.1))

    def _score_content_quality(self, content: str) -> float:
        if len(content) < 100:
            return 0.3
        if len(content) < 300:
            return 0.5
        if len(content) < 500:
            return 0.7
        if len(content) < 1000:
            return 0.85
        return 1.0

    def _score_uniqueness(self, record: dict) -> float:
        fingerprint = record.get("fingerprint", "") or record.get("explanation", "")[:100]
        if not fingerprint:
            return 0.5

        return 0.8

    def _score_structure(self, content: str) -> float:
        sentences = len(re.findall(r'[.!?]+', content))
        words = len(content.split())

        if words < 20:
            return 0.2
        if sentences < 2:
            return 0.3
        if sentences < 5:
            return 0.6
        if sentences < 10:
            return 0.8

        avg_sentence_length = words / max(sentences, 1)
        if 10 <= avg_sentence_length <= 30:
            return 1.0

        return 0.7

    def _run_validation(self, items: list[dict], rejected: list[dict], domain: str, target_size: int) -> dict:
        issues = []
        cat_counts = {}
        sources = []
        quality_scores = []
        text_lengths = []

        for r in items:
            cat = r.get("category", r.get("type", "unknown"))
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            sources.append(r.get("source", ""))
            quality_scores.append(r.get("quality_score", 0))
            text_lengths.append(len(r.get("explanation", r.get("content", ""))))

        count_ratio = len(items) / max(target_size, 1)
        if count_ratio < 0.5 and len(items) > 0:
            issues.append(f"Low record count: {len(items)}/{target_size}")

        dominant_ratio = 0.0
        dominant_cat = "unknown"
        if cat_counts:
            dominant_ratio = max(cat_counts.values()) / len(items) if items else 0
            if dominant_ratio > 0.8:
                dominant_cat = max(cat_counts.items(), key=lambda x: x[1])[0]
                issues.append(f"Category imbalance: {dominant_cat} dominates {dominant_ratio*100:.0f}%")

        avg_quality = sum(quality_scores) / max(len(quality_scores), 1) if quality_scores else 0
        if avg_quality < 70:
            issues.append(f"Low average quality: {avg_quality:.1f}")

        unique_sources = len(set(s for s in sources if s))
        source_diversity = unique_sources / max(len(sources), 1) if sources else 0
        if source_diversity < 0.1 and len(sources) > 0:
            issues.append(f"Low source diversity: {unique_sources} sources")

        avg_length = sum(text_lengths) / max(len(text_lengths), 1) if text_lengths else 0
        if avg_length < 150:
            issues.append(f"Short content: avg {avg_length:.0f} chars")

        overall_score = int(avg_quality) if avg_quality > 0 else 0

        return {
            "record_count": len(items),
            "rejected_count": len(rejected),
            "target_size": target_size,
            "count_ratio": round(count_ratio, 2),
            "category_distribution": cat_counts,
            "avg_quality_score": round(avg_quality, 1),
            "source_diversity": round(source_diversity, 3),
            "unique_sources": unique_sources,
            "avg_text_length": round(avg_length, 0),
            "overall_score": max(0, min(100, overall_score)),
            "issues": issues,
            "rejection_reasons": self._summarize_rejections(rejected)
        }

    def _summarize_rejections(self, rejected: list[dict]) -> dict:
        reasons = {}
        for r in rejected:
            reason = r.get("reason", "unknown")
            reasons[reason] = reasons.get(reason, 0) + 1
        return reasons

    def get_quality_grade(self, score: int) -> str:
        if score >= 90:
            return "A (High Quality - Keep)"
        elif score >= 70:
            return "B (Good - Review)"
        else:
            return "F (Reject)"
