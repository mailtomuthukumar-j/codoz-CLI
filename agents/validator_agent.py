"""
Validator Agent — Dataset health check and quality scoring.

Runs comprehensive health checks on the dataset before packaging.
Computes overall quality score and emits warnings if below threshold.
"""

from typing import Optional

from .base_agent import BaseAgent


class ValidatorAgent(BaseAgent):
    """
    Validator Agent — Validates dataset quality and computes health scores.
    
    Health checks performed:
    - Record count vs target
    - Category distribution
    - Average quality score
    - Source diversity
    - Text length distribution
    - Duplicate content rate
    """

    MINIMUM_QUALITY = 55

    def run(self, items: list[dict], domain: str, target_size: int) -> dict:
        """
        Run validation on classified records.
        
        Args:
            items: List of classified record dictionaries
            domain: Domain being validated
            target_size: Target number of records
            
        Returns:
            Dictionary with records, report, and score
        """
        return self.validate(items, domain, target_size)

    def validate(
        self,
        items: list[dict],
        domain: str,
        target_size: int
    ) -> dict:
        """
        Run comprehensive validation on the dataset.
        
        Args:
            items: List of classified records
            domain: Domain being validated
            target_size: Target number of records
            
        Returns:
            Dictionary with validated records, report, and score
        """
        self.emit("agent:started", {"agent": "validator", "domain": domain})
        self.log_step(f"Validating {len(items)} records (target: {target_size})...")
        
        report = self._run_checks(items, domain, target_size)
        
        overall_score = self._compute_score(report)
        report["overall_score"] = overall_score
        
        self.log_step(
            f"Validation complete: quality score {overall_score}/100 "
            f"({len(report['issues'])} issues)"
        )
        
        if report["issues"]:
            for issue in report["issues"]:
                self.log_step(f"  Issue: {issue}", level="warning")
        
        if overall_score < self.MINIMUM_QUALITY:
            self.emit("quality:warning", {
                "domain": domain,
                "score": overall_score,
                "issues": report["issues"]
            })
            self.log_step(
                f"Quality warning: score {overall_score}/100 — issues: {report['issues']}",
                level="warning"
            )
        
        self.emit("validation:completed", {
            "domain": domain,
            "score": overall_score,
            "records": len(items)
        })
        self.emit("agent:completed", {
            "agent": "validator",
            "score": overall_score,
            "issues": len(report["issues"])
        })
        
        return {
            "records": items,
            "report": report,
            "score": overall_score
        }

    def _run_checks(
        self,
        items: list[dict],
        domain: str,
        target_size: int
    ) -> dict:
        """
        Run all individual health checks.
        
        Args:
            items: List of records to check
            domain: Domain being validated
            target_size: Target number of records
            
        Returns:
            Report dictionary with check results
        """
        issues = []
        
        categories = [r.get("category", "general") for r in items]
        sources = [r.get("source", "") for r in items]
        scores = [r.get("quality_score", 0) for r in items]
        texts = [r.get("text", "") for r in items]
        
        count_ratio = len(items) / max(target_size, 1)
        if count_ratio < 0.7:
            issues.append(f"Only {len(items)}/{target_size} records collected")
        
        cat_counts = {}
        for cat in categories:
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
        
        dominant = 0
        if cat_counts:
            dominant = max(cat_counts.values()) / max(len(categories), 1)
        
        if dominant > 0.7:
            dominant_cat = max(cat_counts.items(), key=lambda x: x[1])[0]
            issues.append(f"Category imbalance: {dominant_cat} dominates {dominant*100:.0f}%")
        
        avg_quality = sum(scores) / max(len(scores), 1)
        if avg_quality < 0.4:
            issues.append(f"Low average quality score: {avg_quality:.2f}")
        
        unique_sources = len(set(s for s in sources if s))
        source_diversity = unique_sources / max(len(sources), 1)
        
        if source_diversity < 0.1:
            issues.append(f"Low source diversity: only {unique_sources} unique sources")
        
        text_lengths = [len(t) for t in texts if t]
        avg_length = sum(text_lengths) / max(len(text_lengths), 1) if text_lengths else 0
        
        if avg_length < 100:
            issues.append(f"Very short average text length: {avg_length:.0f} chars")
        
        fingerprints = set()
        duplicates = 0
        for t in texts:
            fp = t[:100].lower().strip() if t else ""
            if fp in fingerprints:
                duplicates += 1
            fingerprints.add(fp)
        
        dup_rate = duplicates / max(len(texts), 1) if texts else 0
        if dup_rate > 0.3:
            issues.append(f"High duplicate rate: {dup_rate*100:.1f}%")
        
        return {
            "record_count": len(items),
            "target_size": target_size,
            "count_ratio": round(count_ratio, 2),
            "category_distribution": cat_counts,
            "dominant_category_ratio": round(dominant, 2),
            "avg_quality_score": round(avg_quality, 3),
            "source_diversity": round(source_diversity, 3),
            "unique_sources": unique_sources,
            "avg_text_length": round(avg_length, 0),
            "duplicate_rate": round(dup_rate, 3),
            "issues": issues
        }

    def _compute_score(self, report: dict) -> int:
        """
        Compute overall quality score from report.
        
        Args:
            report: Validation report dictionary
            
        Returns:
            Quality score 0-100
        """
        score = 100
        
        count_penalty = max(0, (1 - report["count_ratio"]) * 40)
        score -= count_penalty
        
        if report["dominant_category_ratio"] > 0.5:
            category_penalty = (report["dominant_category_ratio"] - 0.5) * 30
            score -= category_penalty
        
        if report["avg_quality_score"] < 0.5:
            quality_penalty = (0.5 - report["avg_quality_score"]) * 40
            score -= quality_penalty
        
        if report["source_diversity"] < 0.3:
            diversity_penalty = (0.3 - report["source_diversity"]) * 20
            score -= diversity_penalty
        
        if report["duplicate_rate"] > 0.2:
            dup_penalty = (report["duplicate_rate"] - 0.2) * 25
            score -= dup_penalty
        
        issue_count = len(report["issues"])
        if issue_count > 3:
            score -= (issue_count - 3) * 5
        
        return max(0, min(100, int(score)))

    def get_quality_grade(self, score: int) -> str:
        """
        Convert numeric score to letter grade.
        
        Args:
            score: Numeric quality score
            
        Returns:
            Letter grade (A+ to F)
        """
        if score >= 95:
            return "A+"
        elif score >= 90:
            return "A"
        elif score >= 85:
            return "A-"
        elif score >= 80:
            return "B+"
        elif score >= 75:
            return "B"
        elif score >= 70:
            return "B-"
        elif score >= 65:
            return "C+"
        elif score >= 60:
            return "C"
        elif score >= 55:
            return "C-"
        elif score >= 50:
            return "D"
        else:
            return "F"
