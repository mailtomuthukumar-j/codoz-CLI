"""
Quality Scorer Agent — User-centric data quality evaluation.

SCORING FACTORS:
- Intent match accuracy: 30%
- Clinical/technical depth: 25%
- Real-world usefulness: 20%
- Source authority: 15%
- Noise reduction: 10%

QUALITY THRESHOLDS:
- 85-100: ACCEPT (production-ready)
- 70-84: DOWNGRADE (review required)
- below 70: REJECT

USER EXPECTATION MODEL:
- domain: medical, finance, education, etc.
- intent: diabetes, heart disease, programming, etc.
- depth_level: basic, intermediate, clinical/expert
- user_type: student, patient, researcher, developer
"""

import re
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

from .base_agent import BaseAgent


@dataclass
class QualityResult:
    status: str
    quality_score: int
    intent_score: int
    depth_score: int
    usefulness_score: int
    authority_score: int
    noise_score: int
    reason: str
    transformation: Optional[str] = None


class QualityScorerAgent(BaseAgent):
    """
    Quality Scorer — Evaluates dataset from user perspective.
    
    Ensures:
    - Dataset matches user expectation
    - Content is useful, safe, and contextually correct
    - Low-quality or irrelevant data is rejected or downgraded
    """

    SOURCE_AUTHORITY = {
        "gov": 95,
        "edu": 90,
        "org": 80,
        "nih.gov": 95,
        "cdc.gov": 95,
        "who.int": 95,
        "mayoclinic.org": 90,
        "medlineplus.gov": 90,
        "webmd.com": 75,
        "wikipedia.org": 60,
        "medium.com": 50,
        "reddit.com": 30,
        "quora.com": 25,
    }

    CLINICAL_DEPTH_KEYWORDS = {
        "medical": [
            "diagnosis", "treatment", "symptom", "prognosis", "etiology",
            "pathophysiology", "clinical", "patient", "medication", "therapy",
            "contraindication", "dosage", "side effect", "prevalence", "incidence"
        ],
        "technology": [
            "algorithm", "implementation", "architecture", "optimization",
            "framework", "protocol", "specification", "api", "documentation"
        ],
        "finance": [
            "investment", "portfolio", "dividend", "equity", "valuation",
            "risk assessment", "financial statement", "analysis"
        ],
        "education": [
            "curriculum", "pedagogy", "assessment", "learning outcome",
            "instructional", "educational theory"
        ]
    }

    REJECT_PATTERNS = [
        r"^please\s+(like|subscribe|follow|share)",
        r"click\s*here\s*to\s*(buy|subscribe|download)",
        r"limited\s*time\s*offer",
        r"buy\s*now",
        r"follow\s*us\s*on",
        r"copyright\s*\d{4}",
        r"all\s*rights\s*reserved",
        r"cookie\s*(policy|notice)",
        r"privacy\s*policy",
        r"terms\s*(of|and)\s*conditions",
        r"advertisement",
        r"sponsored\s*(content|by)",
    ]

    GENERIC_BLOG_PATTERNS = [
        r"in\s+today'?s\s+(article|post|blog|episode|video)",
        r"welcome\s+back",
        r"i\s+hope\s+(you'?re|you\s+are)\s+(doing\s+well|enjoying)",
        r"let'?s\s+dive\s+(right\s+)?in",
        r"without\s+further\s+ado",
        r"table\s+of\s+contents",
        r"pin\s+this",
        r"share\s+this",
        r"leave\s*a\s+comment",
    ]

    WEAK_CONTENT_PATTERNS = [
        r"^this\s+is\s+(about|related\s+to)",
        r"^there\s+are\s+many",
        r"^some\s+people\s+think",
        r"^it\s+depends",
        r"^generally\s+speaking",
    ]

    def run(self, records: List[dict], intent_config: dict) -> dict:
        return self.score(records, intent_config)

    def score(self, records: List[dict], intent_config: dict) -> dict:
        self.emit("agent:started", {"agent": "quality_scorer"})
        self.log_step(f"Quality scoring {len(records)} records...")

        domain = intent_config.get("primary_domain", "general")
        refined = intent_config.get("refined_domain", "")
        sub_domain = intent_config.get("sub_domain", "")
        intent = sub_domain if sub_domain and sub_domain != "general" else (refined if refined else intent_config.get("intent", "general"))
        depth_level = intent_config.get("depth_level", "intermediate")
        user_type = intent_config.get("user_type", "general")

        scored_records = []
        accepted = 0
        downgraded = 0
        rejected = 0
        transformed = 0

        for record in records:
            result = self._evaluate_record(record, domain, intent, depth_level, user_type)
            
            if result.transformation:
                transformed += 1
                record["content"] = result.transformation
                record["was_transformed"] = True

            record["quality_score"] = result.quality_score
            record["quality_status"] = result.status
            record["quality_reason"] = result.reason
            record["quality_breakdown"] = {
                "intent_match": result.intent_score,
                "depth": result.depth_score,
                "usefulness": result.usefulness_score,
                "authority": result.authority_score,
                "noise": result.noise_score
            }

            if result.status == "accepted":
                accepted += 1
                scored_records.append(record)
            elif result.status == "downgraded":
                downgraded += 1
                record["review_required"] = True
                scored_records.append(record)
            else:
                rejected += 1

        self.log_step(f"Quality: {accepted} accepted, {downgraded} downgraded, {rejected} rejected")
        if transformed > 0:
            self.log_step(f"Transformed: {transformed} weak records")

        self.emit("quality:completed", {
            "total": len(records),
            "accepted": accepted,
            "downgraded": downgraded,
            "rejected": rejected,
            "transformed": transformed
        })

        return {
            "records": scored_records,
            "summary": {
                "total": len(records),
                "accepted": accepted,
                "downgraded": downgraded,
                "rejected": rejected,
                "transformed": transformed
            },
            "avg_quality": sum(r["quality_score"] for r in scored_records) / max(len(scored_records), 1) if scored_records else 0
        }

    def _evaluate_record(self, record: dict, domain: str, intent: str, depth_level: str, user_type: str) -> QualityResult:
        content = (record.get("content", "") or record.get("explanation", "") or "").lower()
        title = (record.get("title", "") or "").lower()
        full_text = content + " " + title

        intent_score = self._score_intent_match(full_text, domain, intent)
        depth_score = self._score_clinical_depth(full_text, domain, depth_level)
        usefulness_score = self._score_real_world_usefulness(full_text, domain, user_type)
        authority_score = self._score_source_authority(record.get("source", ""))
        noise_score = self._score_noise_reduction(full_text, content)

        rejection_reason = self._check_reject_patterns(full_text, content, domain, intent)
        if rejection_reason:
            return QualityResult(
                status="rejected",
                quality_score=0,
                intent_score=0,
                depth_score=0,
                usefulness_score=0,
                authority_score=authority_score,
                noise_score=0,
                reason=rejection_reason
            )

        is_generic = self._check_generic_blog(full_text)
        if is_generic:
            intent_score = max(0, intent_score - 20)

        overall_score = int(
            intent_score * 0.30 +
            depth_score * 0.25 +
            usefulness_score * 0.20 +
            authority_score * 0.15 +
            noise_score * 0.10
        )

        if is_generic and overall_score >= 70:
            transformation = self._try_transform(content, domain, intent)
            if transformation:
                return QualityResult(
                    status="downgraded",
                    quality_score=70,
                    intent_score=intent_score,
                    depth_score=depth_score,
                    usefulness_score=usefulness_score,
                    authority_score=authority_score,
                    noise_score=noise_score,
                    reason="Generic content - transformed to useful format",
                    transformation=transformation
                )
            return QualityResult(
                status="downgraded",
                quality_score=overall_score,
                intent_score=intent_score,
                depth_score=depth_score,
                usefulness_score=usefulness_score,
                authority_score=authority_score,
                noise_score=noise_score,
                reason="Generic blog content - low informational value"
            )

        if overall_score >= 75:
            return QualityResult(
                status="accepted",
                quality_score=overall_score,
                intent_score=intent_score,
                depth_score=depth_score,
                usefulness_score=usefulness_score,
                authority_score=authority_score,
                noise_score=noise_score,
                reason="Production-ready content"
            )
        elif overall_score >= 55:
            return QualityResult(
                status="downgraded",
                quality_score=overall_score,
                intent_score=intent_score,
                depth_score=depth_score,
                usefulness_score=usefulness_score,
                authority_score=authority_score,
                noise_score=noise_score,
                reason="Review required - partial relevance"
            )
        else:
            return QualityResult(
                status="rejected",
                quality_score=overall_score,
                intent_score=intent_score,
                depth_score=depth_score,
                usefulness_score=usefulness_score,
                authority_score=authority_score,
                noise_score=noise_score,
                reason="Below quality threshold - low relevance or depth"
            )

    def _score_intent_match(self, text: str, domain: str, intent: str) -> int:
        score = 60
        
        domain_keywords = self._get_domain_keywords(domain)
        intent_keywords = self._get_intent_keywords(intent)
        
        text_words = set(re.findall(r'\b\w+\b', text.lower()))
        
        domain_matches = len(text_words & domain_keywords)
        intent_matches = len(text_words & intent_keywords)
        
        score += domain_matches * 8
        score += intent_matches * 10
        
        if domain_matches == 0 and intent_matches == 0:
            score = max(0, score - 20)
        
        return min(100, max(0, score))

    def _get_domain_keywords(self, domain: str) -> set:
        keywords = {
            "medical": {"treatment", "patient", "diagnosis", "symptom", "medication", "health", "disease", "doctor", "clinical", "healthcare", "medical"},
            "technology": {"software", "programming", "code", "system", "data", "algorithm", "api", "database", "tech", "digital", "computer"},
            "finance": {"investment", "stock", "market", "financial", "trading", "portfolio", "asset", "risk", "banking", "economy"},
            "education": {"learning", "teaching", "student", "course", "curriculum", "academic", "study", "education", "knowledge"},
            "science": {"research", "experiment", "hypothesis", "theory", "scientific", "data", "analysis", "study", "physics", "chemistry"},
        }
        return keywords.get(domain.lower(), {"information", "general", "about"})

    def _get_intent_keywords(self, intent: str) -> set:
        keywords = {
            "diabetes": {"diabetes", "sugar", "glucose", "insulin", "blood sugar", "diabetic", "pancreas", "a1c", "hypoglycemia"},
            "cardiology": {"heart", "cardiac", "cardiovascular", "blood pressure", "hypertension", "stroke", "cholesterol"},
            "neurology": {"brain", "neural", "cognitive", "mental", "memory", "headache", "neuro"},
            "health": {"health", "medical", "disease", "treatment", "symptom", "diagnosis", "patient", "doctor", "hospital", "medicine", "therapy", "clinical"},
            "general_info": {"information", "about", "overview", "guide", "introduction", "basics"},
            "programming": {"programming", "code", "function", "algorithm", "python", "javascript", "software"},
            "ai_ml": {"machine learning", "neural network", "deep learning", "ai", "model", "training", "algorithm"},
        }
        return keywords.get(intent.lower(), {intent.lower()})

    def _score_clinical_depth(self, text: str, domain: str, depth_level: str) -> int:
        base_score = 50
        
        depth_keywords = self.CLINICAL_DEPTH_KEYWORDS.get(domain.lower(), [])
        text_lower = text.lower()
        
        matches = sum(1 for kw in depth_keywords if kw in text_lower)
        base_score += matches * 10
        
        sentence_count = len(re.findall(r'[.!?]+', text))
        word_count = len(text.split())
        
        if word_count > 200:
            base_score += 10
        if sentence_count > 5:
            base_score += 10
        
        technical_terms = len(re.findall(r'\b[A-Z]{2,}\b', text))
        if technical_terms > 5:
            base_score += 10
        
        if depth_level == "clinical" and base_score < 70:
            return max(0, base_score - 20)
        elif depth_level == "basic" and base_score > 80:
            return base_score
        
        return min(100, max(0, base_score))

    def _score_real_world_usefulness(self, text: str, domain: str, user_type: str) -> int:
        score = 50
        
        action_keywords = {
            "how to", "steps", "instructions", "guide", "tutorial",
            "treatment options", "prevention", "management", "diagnosis",
            "implementation", "example", "best practices", "tips"
        }
        
        matches = sum(3 for kw in action_keywords if kw in text)
        score += matches
        
        question_patterns = [
            r"what\s+is", r"how\s+to", r"why\s+does", r"when\s+should",
            r"who\s+should", r"where\s+can", r"which\s+(is|are)"
        ]
        
        for pattern in question_patterns:
            if re.search(pattern, text):
                score += 5
        
        factual_claims = len(re.findall(r'\d+%?', text))
        if factual_claims > 3:
            score += 10
        
        return min(100, max(0, score))

    def _score_source_authority(self, source: str) -> int:
        source_lower = source.lower()
        
        for pattern, score in self.SOURCE_AUTHORITY.items():
            if pattern in source_lower:
                return score
        
        return 50

    def _score_noise_reduction(self, full_text: str, content: str) -> int:
        score = 100
        
        for pattern in self.REJECT_PATTERNS:
            if re.search(pattern, full_text, re.IGNORECASE):
                score -= 30
        
        excessive_caps = len(re.findall(r'\b[A-Z]{5,}\b', content))
        if excessive_caps > 10:
            score -= 20
        
        repeated_punct = len(re.findall(r'[!?]{2,}', content))
        score -= repeated_punct * 10
        
        return min(100, max(0, score))

    def _check_reject_patterns(self, full_text: str, content: str, domain: str, intent: str) -> Optional[str]:
        for pattern in self.REJECT_PATTERNS:
            if re.search(pattern, full_text, re.IGNORECASE):
                return "Contains promotional/noise content"
        
        intent_keywords = self._get_intent_keywords(intent)
        text_words = set(re.findall(r'\b\w+\b', content))
        
        if len(intent_keywords) > 0:
            relevance = len(text_words & intent_keywords) / len(intent_keywords)
            if relevance < 0.1:
                return "No meaningful intent match - loosely related content"
        
        word_count = len(content.split())
        if word_count < 50:
            return "Content too short - insufficient depth"
        
        return None

    def _check_generic_blog(self, text: str) -> bool:
        for pattern in self.GENERIC_BLOG_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        
        blog_indicators = ["today i want to", "in this post", "let me share", "i'm going to show"]
        for indicator in blog_indicators:
            if indicator in text.lower():
                return True
        
        return False

    def _try_transform(self, content: str, domain: str, intent: str) -> Optional[str]:
        sentences = content.split(".")
        sentences = [s.strip() for s in sentences if s.strip()]
        
        if len(sentences) < 2:
            return None
        
        intent_keywords = list(self._get_intent_keywords(intent))[:3]
        domain_keywords = list(self._get_domain_keywords(domain))[:3]
        
        all_keywords = intent_keywords + domain_keywords
        
        factual_parts = []
        for sentence in sentences:
            sentence_lower = sentence.lower()
            keyword_count = sum(1 for kw in all_keywords if kw in sentence_lower)
            if keyword_count > 0 or len(sentence) > 80:
                factual_parts.append(sentence)
        
        if factual_parts:
            return ". ".join(factual_parts[:5])
        
        return None
