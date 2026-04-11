"""
Dataset Normalizer — Production-grade dataset standardization.

Tasks:
1. Domain normalization (split "medical_diabetes" → domain + subdomain)
2. Type standardization (vague → specific types)
3. Title cleaning
4. Content refinement
5. Keyword improvement
6. Quality score recalculation
"""

import re
from typing import Dict, List, Tuple


class DatasetNormalizer:
    """
    Dataset Normalizer — Production-grade dataset standardization.
    """

    DOMAIN_MAP = {
        "medical_diabetes": ("medical", "diabetes"),
        "medical_cardiology": ("medical", "cardiology"),
        "medical_neurology": ("medical", "neurology"),
        "medical_oncology": ("medical", "oncology"),
        "medical_general": ("medical", "general"),
        "finance_trading": ("finance", "trading"),
        "finance_investing": ("finance", "investing"),
        "finance_banking": ("finance", "banking"),
        "finance_crypto": ("finance", "crypto"),
        "technology_programming": ("technology", "programming"),
        "technology_ai_ml": ("technology", "ai_ml"),
        "technology_cybersecurity": ("technology", "cybersecurity"),
        "education_general": ("education", "general"),
        "science_biology": ("science", "biology"),
        "science_physics": ("science", "physics"),
        "general": ("general", "general"),
    }

    TYPE_MAP = {
        "information": "explanation",
        "guide": "tutorial",
        "reference": "information",
        "review": "information",
        "article": "explanation",
        "general": "information",
    }

    MEDICAL_TYPES = {
        "condition_overview": ["diabetes", "cancer", "disease", "chronic", "illness", "condition"],
        "symptom": ["symptom", "sign", "warning", "presentation"],
        "treatment": ["treatment", "therapy", "management", "care", "procedure"],
        "medication": ["drug", "medication", "prescription", "insulin", "pill"],
        "lifestyle": ["diet", "exercise", "lifestyle", "habit", "nutrition"],
        "risk_factor": ["risk", "factor", "cause", "prevention", "complication"],
        "diagnosis": ["diagnosis", "test", "screening", "detection"],
        "patient_data": ["patient", "case", "history", "record"],
    }

    TECH_TYPES = {
        "programming": ["code", "programming", "python", "javascript", "function"],
        "tutorial": ["tutorial", "guide", "how to", "learn", "example"],
        "explanation": ["explain", "what is", "understanding", "concept"],
        "reference": ["reference", "documentation", "api", "specification"],
        "information": ["information", "overview", "introduction"],
    }

    def __init__(self, default_domain: str = "general", default_subdomain: str = "general"):
        self.default_domain = default_domain
        self.default_subdomain = default_subdomain
        self.stats = {
            "normalized": 0,
            "types_fixed": 0,
            "titles_cleaned": 0,
            "scores_recalculated": 0,
        }

    def normalize_record(self, record: dict) -> dict:
        normalized = {}

        normalized["id"] = record.get("id", str(record.get("_id", ""))[:8]) or self._generate_id()

        domain_str = record.get("domain", self.default_domain)
        normalized["domain"], normalized["subdomain"] = self._normalize_domain(domain_str)

        normalized["intent"] = record.get("intent", normalized["subdomain"])

        normalized["type"] = self._standardize_type(
            record.get("type", record.get("category", "")),
            record.get("explanation", record.get("text", "")),
            normalized["domain"]
        )

        content = record.get("explanation", record.get("text", ""))
        normalized["title"] = self._clean_title(
            record.get("title", ""),
            content,
            normalized["type"]
        )
        normalized["content"] = content

        normalized["keywords"] = self._extract_keywords(
            content,
            normalized["domain"],
            normalized["subdomain"]
        )

        original_score = record.get("quality_score", 50)
        if original_score > 1:
            original_score = int(original_score * 100)
        normalized["quality_score"] = self._recalculate_score(normalized, original_score)

        normalized["source"] = record.get("source", "")
        normalized["language"] = "en"
        normalized["clean"] = True

        self.stats["normalized"] += 1

        return normalized

    def _generate_id(self) -> str:
        import uuid
        return str(uuid.uuid4())[:8]

    def _normalize_domain(self, domain: str) -> Tuple[str, str]:
        domain_lower = domain.lower().strip()

        if domain_lower in self.DOMAIN_MAP:
            return self.DOMAIN_MAP[domain_lower]

        if "_" in domain_lower:
            parts = domain_lower.split("_", 1)
            return parts[0], parts[1] if len(parts) > 1 else "general"

        return domain_lower if domain_lower else self.default_domain, "general"

    def _standardize_type(self, record_type: str, content: str, domain: str) -> str:
        original_type = (record_type or "").lower().strip()

        if original_type in self.TYPE_MAP:
            return self.TYPE_MAP[original_type]

        if not original_type:
            original_type = "information"

        if domain == "medical":
            return self._medical_type_from_content(content, original_type)
        elif domain == "technology":
            return self._tech_type_from_content(content, original_type)

        return original_type if original_type else "information"

    def _medical_type_from_content(self, content: str, fallback: str) -> str:
        content_lower = content.lower()

        type_scores = {}
        for med_type, keywords in self.MEDICAL_TYPES.items():
            score = sum(1 for kw in keywords if kw in content_lower)
            type_scores[med_type] = score

        best_type = max(type_scores.items(), key=lambda x: x[1], default=(fallback, 0))

        if best_type[1] > 0:
            self.stats["types_fixed"] += 1
            return best_type[0]

        return fallback if fallback else "explanation"

    def _tech_type_from_content(self, content: str, fallback: str) -> str:
        content_lower = content.lower()

        type_scores = {}
        for tech_type, keywords in self.TECH_TYPES.items():
            score = sum(1 for kw in keywords if kw in content_lower)
            type_scores[tech_type] = score

        best_type = max(type_scores.items(), key=lambda x: x[1], default=(fallback, 0))

        if best_type[1] > 0:
            self.stats["types_fixed"] += 1
            return best_type[0]

        return fallback if fallback else "tutorial"

    def _clean_title(self, title: str, content: str, record_type: str) -> str:
        if not title and content:
            sentences = re.split(r'[.!?]+', content)
            for s in sentences:
                s = s.strip()
                if len(s) > 20:
                    title = s
                    break

        if not title:
            return "Untitled"

        title = re.sub(r'^["\'\(\[\s]+|["\'\)\]\s]+$', '', title.strip())
        title = re.sub(r'\.{2,}', '.', title)
        title = re.sub(r'\s+', ' ', title)

        words = title.split()
        cleaned = []
        prev = ""
        for word in words:
            if word.lower() != prev.lower():
                cleaned.append(word)
                prev = word
        title = ' '.join(cleaned)

        noise_patterns = [
            r'^(top\s+\d+)',
            r'^(best\s+)',
            r'^\d+\s+(ways|tips|things)',
            r'^(updated|written|posted)\s+',
        ]
        for pattern in noise_patterns:
            title = re.sub(pattern, '', title, flags=re.IGNORECASE).strip()

        if len(title) > 120:
            title = title[:117].rsplit(' ', 1)[0] + "..."

        if title and not title[0].isupper():
            title = title[0].upper() + title[1:]

        self.stats["titles_cleaned"] += 1

        return title if title else "Untitled"

    def _extract_keywords(self, content: str, domain: str, subdomain: str) -> List[str]:
        content_lower = content.lower()

        words = re.findall(r'\b[a-z]{4,}\b', content_lower)

        stopwords = {
            'the', 'and', 'is', 'in', 'to', 'of', 'a', 'for', 'on', 'with',
            'by', 'at', 'from', 'or', 'an', 'as', 'are', 'was', 'be', 'this',
            'that', 'it', 'not', 'have', 'has', 'had', 'but', 'will', 'can',
            'your', 'you', 'all', 'may', 'more', 'been', 'than', 'they', 'which',
            'what', 'when', 'where', 'who', 'how', 'each', 'other', 'some',
            'such', 'only', 'very', 'just', 'even', 'still', 'also', 'now',
            'here', 'there', 'then', 'about', 'into', 'over', 'these', 'those'
        }

        word_freq = {}
        for word in words:
            if word not in stopwords and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)

        keywords = [word for word, _ in sorted_words[:15]]

        if subdomain and subdomain != "general" and subdomain not in keywords[:5]:
            keywords = [subdomain] + keywords[:14]

        return keywords[:12] if keywords else ["knowledge"]

    def _recalculate_score(self, record: dict, original_score: int) -> int:
        content = record.get("content", "")
        title = record.get("title", "")
        keywords = record.get("keywords", [])

        correctness = 0.4
        if len(content) >= 200:
            correctness += 0.2
        if title and title != "Untitled":
            correctness += 0.2

        cleanliness = 0.25
        if not re.search(r'(click|buy|shop|subscribe|free)', content.lower()):
            cleanliness += 0.15
        if len(title) <= 120:
            cleanliness += 0.1

        relevance = 0.25
        if len(keywords) >= 5:
            relevance += 0.15
        if len(content) >= 300:
            relevance += 0.1

        structure = 0.1
        sentences = content.count('.') + content.count('!') + content.count('?')
        if sentences >= 3:
            structure += 0.1

        score = int(correctness * 40 + cleanliness * 25 + relevance * 25 + structure * 10)

        self.stats["scores_recalculated"] += 1

        return max(0, min(100, score))

    def get_stats(self) -> dict:
        return self.stats
