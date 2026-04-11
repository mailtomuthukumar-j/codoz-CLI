"""
Dataset Correction Agent — Intent alignment and content validation.

CORE TASK:
- Validate intent vs content match
- Detect weak or unrelated medical information
- Decide: ACCEPT / REWRITE / REJECT

QUALITY SCORING:
- Intent match accuracy: 40%
- Medical depth: 30%
- Clinical relevance: 20%
- Noise level: 10%

THRESHOLDS:
- 90-100: ACCEPT
- 70-89: REWRITE
- <70: REJECT
"""

import re
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict

from .base_agent import BaseAgent


@dataclass
class CorrectionResult:
    status: str
    original_score: int
    final_score: int
    reason: str
    fixed_content: Optional[str] = None


class CorrectionAgent(BaseAgent):
    """
    Dataset Correction Agent — Quality enforcement for intent alignment.
    """

    INTENT_REQUIREMENTS = {
        "diabetes": {
            "required_keywords": [
                "diabetes", "blood sugar", "glucose", "insulin",
                "type 1", "type 2", "prediabetes", "hyperglycemia"
            ],
            "clinical_keywords": [
                "insulin", "pancreas", "blood glucose", "hba1c",
                "treatment", "medication", "symptoms", "complications"
            ]
        },
        "cardiology": {
            "required_keywords": [
                "heart", "cardiac", "cardiovascular", "blood pressure",
                "hypertension", "cholesterol", "coronary"
            ],
            "clinical_keywords": [
                "heart attack", "stroke", "arrhythmia", "treatment",
                "medication", "symptoms", "diagnosis"
            ]
        },
        "neurology": {
            "required_keywords": [
                "brain", "neural", "cognitive", "mental", "neurological"
            ],
            "clinical_keywords": [
                "diagnosis", "treatment", "symptoms", "therapy",
                "brain function", "nervous system"
            ]
        },
        "programming": {
            "required_keywords": [
                "programming", "code", "function", "algorithm", "software"
            ],
            "technical_keywords": [
                "syntax", "runtime", "api", "framework", "implementation"
            ]
        }
    }

    REJECT_PATTERNS = [
        r"^this\s+article\s+is\s+about",
        r"^in\s+this\s+(article|post|blog)",
        r"^welcome\s+back",
        r"^i\s+hope\s+you",
        r"^let\s+me\s+tell\s+you",
        r"^today\s+we\s+will",
        r"click\s+here\s+to",
        r"^please\s+(subscribe|like|share)",
        r"copyright\s*\d{4}",
        r"all\s+rights\s+reserved",
        r"advertisement",
    ]

    WEAK_CONTENT_PATTERNS = [
        r"^there\s+is\s+(a|an|some)",
        r"^many\s+people",
        r"^some\s+think",
        r"^it\s+can\s+be",
        r"^generally\s+speaking",
        r"^somewhat\s+related",
    ]

    def run(self, records: List[dict], intent: str) -> dict:
        return self.correct(records, intent)

    def correct(self, records: List[dict], intent: str) -> dict:
        self.emit("agent:started", {"agent": "correction", "intent": intent})
        self.log_step(f"Correcting {len(records)} records...")

        intent_lower = intent.lower()
        intent_key = self._get_intent_key(intent_lower)

        results = []
        accepted = 0
        rewritten = 0
        rejected = 0

        for record in records:
            result = self._correct_record(record, intent_lower, intent_key)
            results.append(asdict(result))

            if result.status == "accepted":
                accepted += 1
            elif result.status == "rewritten":
                rewritten += 1
            else:
                rejected += 1

        self.log_step(f"Results: {accepted} accepted, {rewritten} rewritten, {rejected} rejected")

        self.emit("correction:completed", {
            "intent": intent,
            "total": len(records),
            "accepted": accepted,
            "rewritten": rewritten,
            "rejected": rejected
        })

        return {
            "results": results,
            "summary": {
                "total": len(records),
                "accepted": accepted,
                "rewritten": rewritten,
                "rejected": rejected
            }
        }

    def _get_intent_key(self, intent: str) -> str:
        for key in self.INTENT_REQUIREMENTS:
            if key in intent:
                return key
        return "general"

    def _correct_record(self, record: dict, intent: str, intent_key: str) -> CorrectionResult:
        content = (record.get("content", "") or record.get("explanation", "")).lower()
        title = (record.get("title", "")).lower()
        full_text = f"{title} {content}"

        original_score = self._calculate_score(full_text, intent_key)

        if self._should_reject(full_text, intent_key):
            return CorrectionResult(
                status="rejected",
                original_score=original_score,
                final_score=0,
                reason="Intent mismatch or no medical/training value"
            )

        if original_score >= 90:
            return CorrectionResult(
                status="accepted",
                original_score=original_score,
                final_score=original_score,
                reason="Production-ready content with strong intent match"
            )

        if self._is_weak_but_relevant(content, intent_key):
            fixed = self._rewrite_content(content, title, intent, intent_key)
            fixed_score = self._calculate_score(fixed.lower(), intent_key)

            if fixed_score > original_score + 10:
                return CorrectionResult(
                    status="rewritten",
                    original_score=original_score,
                    final_score=fixed_score,
                    reason="Content improved to match intent",
                    fixed_content=fixed
                )

        if original_score >= 70:
            return CorrectionResult(
                status="accepted",
                original_score=original_score,
                final_score=original_score,
                reason="Acceptable content with partial intent match"
            )

        return CorrectionResult(
            status="rejected",
            original_score=original_score,
            final_score=0,
            reason="Below quality threshold - insufficient intent match"
        )

    def _calculate_score(self, text: str, intent_key: str) -> int:
        if intent_key not in self.INTENT_REQUIREMENTS:
            return self._generic_score(text)

        config = self.INTENT_REQUIREMENTS[intent_key]
        required = config["required_keywords"]
        clinical = config.get("clinical_keywords", config.get("technical_keywords", []))

        required_matches = sum(1 for kw in required if kw in text)
        clinical_matches = sum(1 for kw in clinical if kw in text)

        intent_score = min(100, required_matches * 15 + 30)

        depth_score = min(100, clinical_matches * 12 + 20)

        clinical_relevance = 50
        if required_matches >= 2:
            clinical_relevance = 80
        if required_matches >= 3 and clinical_matches >= 2:
            clinical_relevance = 100

        noise_penalty = 0
        for pattern in self.REJECT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                noise_penalty += 15

        overall = (
            intent_score * 0.40 +
            depth_score * 0.30 +
            clinical_relevance * 0.20 +
            max(0, 100 - noise_penalty) * 0.10
        )

        return max(0, min(100, int(overall)))

    def _generic_score(self, text: str) -> int:
        score = 50

        words = len(text.split())
        if words > 100:
            score += 10
        if words > 200:
            score += 10

        factual_terms = len(re.findall(r'\d+%?', text))
        if factual_terms > 3:
            score += 15

        return min(100, max(0, score))

    def _should_reject(self, text: str, intent_key: str) -> bool:
        for pattern in self.REJECT_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True

        if intent_key in self.INTENT_REQUIREMENTS:
            config = self.INTENT_REQUIREMENTS[intent_key]
            required = config["required_keywords"]

            matches = sum(1 for kw in required if kw in text)
            if matches == 0:
                return True

        return False

    def _is_weak_but_relevant(self, content: str, intent_key: str) -> bool:
        if intent_key not in self.INTENT_REQUIREMENTS:
            return False

        config = self.INTENT_REQUIREMENTS[intent_key]
        required = config["required_keywords"]

        matches = sum(1 for kw in required if kw in content)

        if matches >= 1 and matches < 2:
            for pattern in self.WEAK_CONTENT_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return True

        return False

    def _rewrite_content(self, content: str, title: str, intent: str, intent_key: str) -> str:
        config = self.INTENT_REQUIREMENTS.get(intent_key, {})
        required = config.get("required_keywords", [])
        clinical = config.get("clinical_keywords", config.get("technical_keywords", []))

        sentences = [s.strip() for s in content.split(".") if s.strip()]

        factual_sentences = []
        for sentence in sentences:
            sentence_lower = sentence.lower()
            keyword_count = sum(1 for kw in required + clinical if kw in sentence_lower)
            if keyword_count > 0 or len(sentence) > 50:
                factual_sentences.append(sentence)

        if factual_sentences:
            rewritten = ". ".join(factual_sentences[:5])
            return rewritten

        return content


def correct_dataset_records(records: List[dict], intent: str) -> dict:
    """
    Standalone function for dataset correction.
    Returns JSON-compatible dict with results.
    """
    agent = CorrectionAgent("correction", "", "", None, None, None)
    return agent.correct(records, intent)
