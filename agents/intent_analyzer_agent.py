"""
Intent Analyzer Agent — Domain refinement and intent extraction.

Analyzes user input and extracts:
- Primary Domain
- Sub-intent
- User Goal
- Refined search terms
"""

import re
from typing import Dict, List, Optional, Tuple

from .base_agent import BaseAgent


class IntentAnalyzerAgent(BaseAgent):
    """
    Intent Analyzer — Intelligent domain refinement and intent extraction.
    """

    DOMAIN_MAP = {
        "medical": {
            "keywords": ["medical", "health", "healthcare", "patient", "hospital", "doctor", "disease", "treatment"],
            "sub_domains": {
                "diabetes": ["diabetes", "sugar", "glucose", "insulin", "blood sugar", "diabetic"],
                "cardiology": ["heart", "cardiac", "cardiovascular", "blood pressure", "hypertension", "stroke"],
                "neurology": ["brain", "neural", "cognitive", "mental", "alzheimer", "parkinson"],
                "oncology": ["cancer", "tumor", "chemotherapy", "oncology", "malignant"],
                "pediatrics": ["child", "infant", "baby", "pediatric", "vaccination"],
                "dermatology": ["skin", "dermal", "acne", "eczema", "rash"],
                "general": ["general", "wellness", "preventive", "checkup"]
            }
        },
        "finance": {
            "keywords": ["finance", "financial", "money", "banking", "investment", "trading", "stock"],
            "sub_domains": {
                "trading": ["trading", "day trading", "forex", "algorithmic", "market analysis"],
                "investing": ["investing", "stocks", "bonds", "portfolio", "dividend"],
                "banking": ["banking", "loans", "mortgage", "credit", "savings"],
                "crypto": ["cryptocurrency", "bitcoin", "blockchain", "defi", "nft"],
                "accounting": ["accounting", "tax", "bookkeeping", "audit", "financial statements"]
            }
        },
        "education": {
            "keywords": ["education", "learning", "teaching", "academic", "school", "university"],
            "sub_domains": {
                "elearning": ["elearning", "online course", "mooc", "tutorial", "video learning"],
                "k12": ["k12", "primary", "secondary", "classroom", "student"],
                "higher_ed": ["university", "college", "degree", "research", "academic"],
                "professional": ["certification", "training", "skills", "career development"]
            }
        },
        "technology": {
            "keywords": ["technology", "tech", "software", "computer", "programming", "ai", "data"],
            "sub_domains": {
                "programming": ["programming", "coding", "python", "javascript", "software development"],
                "ai_ml": ["ai", "machine learning", "deep learning", "neural network", "nlp"],
                "cybersecurity": ["security", "cyber", "encryption", "hacking", "privacy"],
                "cloud": ["cloud", "aws", "azure", "gcp", "infrastructure", "devops"],
                "web_dev": ["web", "frontend", "backend", "api", "database"]
            }
        },
        "science": {
            "keywords": ["science", "scientific", "research", "physics", "chemistry", "biology"],
            "sub_domains": {
                "physics": ["physics", "quantum", "mechanics", "thermodynamics"],
                "chemistry": ["chemistry", "chemical", "molecular", "reactions"],
                "biology": ["biology", "bio", "genetics", "ecology", "microbiology"],
                "research": ["research", "study", "experiment", "hypothesis"]
            }
        },
        "food": {
            "keywords": ["food", "cooking", "nutrition", "diet", "recipes", "cuisine"],
            "sub_domains": {
                "recipes": ["recipe", "cooking", "meal", "chef", "kitchen"],
                "nutrition": ["nutrition", "calories", "vitamins", "diet", "healthy"],
                "diet": ["diet", "weight loss", "keto", "vegan", "organic"]
            }
        },
        "sports": {
            "keywords": ["sports", "fitness", "athlete", "game", "tournament", "league"],
            "sub_domains": {
                "training": ["training", "workout", "fitness", "exercise", "gym"],
                "analytics": ["analytics", "statistics", "performance", "metrics"],
                "fantasy": ["fantasy", "draft", "player ranking"]
            }
        }
    }

    def run(self, user_input: str, default_domain: str = "") -> dict:
        return self.analyze(user_input, default_domain)

    def analyze(self, user_input: str, default_domain: str = "") -> dict:
        self.emit("agent:started", {"agent": "intent_analyzer"})
        self.log_step(f"Analyzing intent: '{user_input}'")

        input_lower = user_input.lower()
        
        domain = self._extract_domain(input_lower, default_domain)
        
        sub_domain, refined_intent = self._extract_sub_intent(input_lower, domain)
        
        search_terms = self._generate_search_terms(domain, sub_domain, input_lower)
        
        result = {
            "original_input": user_input,
            "primary_domain": domain,
            "sub_domain": sub_domain,
            "refined_intent": refined_intent,
            "user_goal": self._infer_goal(input_lower),
            "search_terms": search_terms,
            "refined_domain": f"{domain}_{sub_domain}" if sub_domain != "general" else domain
        }

        self.log_step(f"Intent: {domain} > {sub_domain}")
        self.log_step(f"Goal: {result['user_goal']}")

        self.emit("intent:analyzed", result)

        return result

    def _extract_domain(self, input_lower: str, default_domain: str) -> str:
        input_words = set(re.findall(r'\b\w+\b', input_lower))
        
        best_domain = default_domain.lower() if default_domain else "general"
        best_score = 0
        
        for domain, config in self.DOMAIN_MAP.items():
            keywords = set(config["keywords"])
            score = len(input_words & keywords)
            if score > best_score:
                best_score = score
                best_domain = domain
        
        return best_domain

    def _extract_sub_intent(self, input_lower: str, domain: str) -> Tuple[str, str]:
        if domain == "general" or domain not in self.DOMAIN_MAP:
            return "general", input_lower
        
        domain_config = self.DOMAIN_MAP[domain]
        sub_domains = domain_config.get("sub_domains", {})
        
        best_sub = "general"
        best_intent = input_lower
        best_score = 0
        
        input_words = set(re.findall(r'\b\w+\b', input_lower))
        
        for sub, keywords in sub_domains.items():
            all_keywords = set()
            for kw in keywords:
                for word in kw.lower().split():
                    all_keywords.add(word)
            
            score = len(input_words & all_keywords)
            
            if score > best_score:
                best_score = score
                best_sub = sub
                best_intent = " ".join(keywords[:3])
        
        return best_sub, best_intent

    def _infer_goal(self, input_lower: str) -> str:
        goals = {
            "dataset": ["dataset", "data", "collection", "records", "logs"],
            "analysis": ["analysis", "analytics", "insights", "patterns"],
            "learning": ["learn", "study", "education", "tutorial", "guide"],
            "monitoring": ["monitor", "tracking", "watch", "alert"],
            "research": ["research", "study", "investigation", "paper"]
        }
        
        for goal, keywords in goals.items():
            if any(kw in input_lower for kw in keywords):
                return goal
        
        return "dataset"

    def _generate_search_terms(self, domain: str, sub_domain: str, original: str) -> List[str]:
        terms = []
        
        if sub_domain != "general":
            sub_config = self.DOMAIN_MAP.get(domain, {}).get("sub_domains", {}).get(sub_domain, [])
            terms.extend(sub_config[:5])
        
        original_terms = re.findall(r'\b[a-z]{4,}\b', original)
        terms.extend(original_terms[:5])
        
        return list(dict.fromkeys(terms))[:10]
