"""
Validator Agent — Dataset quality validation with strict scoring.

Quality Score (0-100):
- Cleanliness: 30%
- Relevance to domain: 30%
- Uniqueness: 20%
- Structure quality: 20%

Thresholds:
- < 50: Junk
- 50-70: Acceptable
- 70-85: Good
- 85-100: High Quality
"""

from .base_agent import BaseAgent


class ValidatorAgent(BaseAgent):
    """
    Validator Agent — Strict dataset quality validation.
    """

    MINIMUM_QUALITY = 50

    def run(self, items: list[dict], domain: str, target_size: int) -> dict:
        return self.validate(items, domain, target_size)

    def validate(self, items: list[dict], domain: str, target_size: int) -> dict:
        self.emit("agent:started", {"agent": "validator", "domain": domain})
        self.log_step(f"Validating {len(items)} records (target: {target_size})...")

        report = self._run_validation(items, domain, target_size)
        overall_score = report["overall_score"]

        self.log_step(f"Validation: quality score {overall_score}/100")

        if report["issues"]:
            for issue in report["issues"]:
                self.log_step(f"  - {issue}", level="warning")

        if overall_score < self.MINIMUM_QUALITY:
            self.emit("quality:warning", {
                "domain": domain,
                "score": overall_score,
                "issues": report["issues"]
            })

        self.emit("validation:completed", {
            "domain": domain,
            "score": overall_score,
            "records": len(items)
        })

        return {
            "records": items,
            "report": report,
            "score": overall_score
        }

    def _run_validation(self, items: list[dict], domain: str, target_size: int) -> dict:
        issues = []

        categories = [r.get("category", "unknown") for r in items]
        sources = [r.get("source", "") for r in items]
        quality_scores = [r.get("quality_score", 0) for r in items]
        texts = [r.get("explanation", r.get("text", "")) for r in items]

        count_ratio = len(items) / max(target_size, 1)
        if count_ratio < 0.5:
            issues.append(f"Low record count: {len(items)}/{target_size}")

        cat_counts = {}
        for cat in categories:
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        if cat_counts:
            dominant_ratio = max(cat_counts.values()) / len(categories)
            if dominant_ratio > 0.8:
                dominant_cat = max(cat_counts.items(), key=lambda x: x[1])[0]
                issues.append(f"Category imbalance: {dominant_cat} dominates {dominant_ratio*100:.0f}%")

        avg_quality = sum(quality_scores) / max(len(quality_scores), 1) if quality_scores else 0
        if avg_quality < 0.5:
            issues.append(f"Low quality records: avg score {avg_quality:.2f}")

        unique_sources = len(set(s for s in sources if s))
        source_diversity = unique_sources / max(len(sources), 1)
        if source_diversity < 0.1:
            issues.append(f"Low source diversity: {unique_sources} sources")

        text_lengths = [len(t) for t in texts if t]
        avg_length = sum(text_lengths) / max(len(text_lengths), 1) if text_lengths else 0
        if avg_length < 100:
            issues.append(f"Short content: avg {avg_length:.0f} chars")

        duplicates = 0
        seen = set()
        for t in texts:
            fp = t[:100].lower().strip() if t else ""
            if fp in seen:
                duplicates += 1
            seen.add(fp)
        dup_rate = duplicates / max(len(texts), 1)
        if dup_rate > 0.2:
            issues.append(f"Duplicate content: {dup_rate*100:.1f}%")

        cleanliness_score = 0.0
        if avg_quality >= 0.7:
            cleanliness_score = 1.0
        elif avg_quality >= 0.5:
            cleanliness_score = 0.7
        elif avg_quality >= 0.3:
            cleanliness_score = 0.4
        else:
            cleanliness_score = 0.2

        relevance_score = 1.0 - (dominant_ratio if dominant_ratio > 0.5 else 0)

        uniqueness_score = source_diversity if source_diversity > 0.2 else source_diversity + 0.3

        structure_score = 0.5
        if avg_length >= 200:
            structure_score += 0.3
        elif avg_length >= 100:
            structure_score += 0.2
        else:
            structure_score += 0.1

        overall_score = int(
            cleanliness_score * 30 +
            relevance_score * 30 +
            uniqueness_score * 20 +
            structure_score * 20
        )

        return {
            "record_count": len(items),
            "target_size": target_size,
            "count_ratio": round(count_ratio, 2),
            "category_distribution": cat_counts,
            "avg_quality_score": round(avg_quality, 3),
            "source_diversity": round(source_diversity, 3),
            "unique_sources": unique_sources,
            "avg_text_length": round(avg_length, 0),
            "duplicate_rate": round(dup_rate, 3),
            "overall_score": max(0, min(100, overall_score)),
            "issues": issues
        }

    def get_quality_grade(self, score: int) -> str:
        if score >= 85:
            return "A (High Quality)"
        elif score >= 70:
            return "B (Good)"
        elif score >= 50:
            return "C (Acceptable)"
        else:
            return "F (Junk)"
