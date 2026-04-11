"""
Intent Analyzer Agent — Enhanced domain refinement and intent extraction.

Phase 4: Auto Domain Intelligence
- Detects hidden intent from user input
- Overrides wrong domain labels
- Normalizes domain taxonomy
- Extracts hierarchical domain structure (domain > subdomain > intent)

Example transformations:
- "medical + sugar patient" → domain: medical, subdomain: diabetes, intent: diabetes_management
- "medical + heart" → domain: medical, subdomain: cardiology, intent: cardiovascular_health
- "tech + learn python" → domain: technology, subdomain: programming, intent: python_learning
"""

import re
from typing import Dict, List, Optional, Tuple, Set

from .base_agent import BaseAgent


class IntentAnalyzerAgent(BaseAgent):
    """
    Intent Analyzer — Intelligent domain refinement with Auto Domain Intelligence.
    """

    DOMAIN_MAP = {
        "medical": {
            "keywords": {"medical", "health", "healthcare", "patient", "hospital", "doctor", "disease", "treatment", "clinical", "physician"},
            "sub_domains": {
                "diabetes": {
                    "keywords": {"diabetes", "sugar", "glucose", "insulin", "blood sugar", "diabetic", "hypoglycemia", "hyperglycemia", "a1c", "pancreas"},
                    "intent_patterns": ["management", "treatment", "care", "control"]
                },
                "cardiology": {
                    "keywords": {"heart", "cardiac", "cardiovascular", "blood pressure", "hypertension", "stroke", "heartbeat", "cholesterol", "artery"},
                    "intent_patterns": ["health", "prevention", "treatment", "risk"]
                },
                "neurology": {
                    "keywords": {"brain", "neural", "cognitive", "mental", "alzheimer", "parkinson", "neuro", "memory", "headache", "migraine"},
                    "intent_patterns": ["disorder", "treatment", "care", "management"]
                },
                "oncology": {
                    "keywords": {"cancer", "tumor", "chemotherapy", "oncology", "malignant", "carcinoma", "lymphoma", "leukemia", "radiation"},
                    "intent_patterns": ["treatment", "therapy", "diagnosis", "care"]
                },
                "pediatrics": {
                    "keywords": {"child", "infant", "baby", "pediatric", "vaccination", "pediatrician", "neonatal", "childhood"},
                    "intent_patterns": ["care", "development", "health", "vaccination"]
                },
                "dermatology": {
                    "keywords": {"skin", "dermal", "acne", "eczema", "rash", "dermatitis", "psoriasis", "skin cancer", "dermatologist"},
                    "intent_patterns": ["treatment", "care", "management", "prevention"]
                },
                "general": {
                    "keywords": {"general", "wellness", "preventive", "checkup", "annual", "routine", "screening"},
                    "intent_patterns": ["health", "prevention", "wellness"]
                }
            }
        },
        "finance": {
            "keywords": {"finance", "financial", "money", "banking", "investment", "trading", "stock", "wealth"},
            "sub_domains": {
                "trading": {
                    "keywords": {"trading", "day trading", "forex", "algorithmic", "market analysis", "technical analysis", "candlestick"},
                    "intent_patterns": ["strategy", "analysis", "execution", "profit"]
                },
                "investing": {
                    "keywords": {"investing", "stocks", "bonds", "portfolio", "dividend", "equity", "value investing", "long term"},
                    "intent_patterns": ["growth", "returns", "allocation", "diversification"]
                },
                "banking": {
                    "keywords": {"banking", "loans", "mortgage", "credit", "savings", "checking", "account", "interest rate"},
                    "intent_patterns": ["management", "planning", "services"]
                },
                "crypto": {
                    "keywords": {"cryptocurrency", "bitcoin", "blockchain", "defi", "nft", "ethereum", "wallet", "token", "defi", "web3"},
                    "intent_patterns": ["trading", "investment", "defi", "mining"]
                },
                "accounting": {
                    "keywords": {"accounting", "tax", "bookkeeping", "audit", "financial statements", "balance sheet", "income statement"},
                    "intent_patterns": ["reporting", "compliance", "analysis"]
                },
                "general": {
                    "keywords": {"finance", "financial planning", "money management", "wealth"},
                    "intent_patterns": ["planning", "management"]
                }
            }
        },
        "technology": {
            "keywords": {"technology", "tech", "software", "computer", "programming", "ai", "data", "computing", "digital"},
            "sub_domains": {
                "programming": {
                    "keywords": {"programming", "coding", "python", "javascript", "software development", "java", "c++", "rust", "golang", "typescript"},
                    "intent_patterns": ["development", "learning", "tutorial", "best practices"]
                },
                "ai_ml": {
                    "keywords": {"ai", "machine learning", "deep learning", "neural network", "nlp", "artificial intelligence", "gpt", "llm", "transformer"},
                    "intent_patterns": ["development", "research", "application", "learning"]
                },
                "cybersecurity": {
                    "keywords": {"security", "cyber", "encryption", "hacking", "privacy", "vulnerability", "penetration", "firewall", "malware"},
                    "intent_patterns": ["protection", "prevention", "detection", "response"]
                },
                "cloud": {
                    "keywords": {"cloud", "aws", "azure", "gcp", "infrastructure", "devops", "kubernetes", "docker", "serverless"},
                    "intent_patterns": ["deployment", "management", "optimization"]
                },
                "web_dev": {
                    "keywords": {"web", "frontend", "backend", "api", "database", "html", "css", "react", "node", "sql", "mongodb"},
                    "intent_patterns": ["development", "design", "optimization"]
                },
                "general": {
                    "keywords": {"technology", "tech", "software", "computing"},
                    "intent_patterns": ["general", "overview"]
                }
            }
        },
        "education": {
            "keywords": {"education", "learning", "teaching", "academic", "school", "university", "course", "study"},
            "sub_domains": {
                "elearning": {
                    "keywords": {"elearning", "online course", "mooc", "tutorial", "video learning", "udemy", "coursera", "edx"},
                    "intent_patterns": ["learning", "skill development", "certification"]
                },
                "k12": {
                    "keywords": {"k12", "primary", "secondary", "classroom", "student", "elementary", "middle school", "high school"},
                    "intent_patterns": ["education", "development", "learning"]
                },
                "higher_ed": {
                    "keywords": {"university", "college", "degree", "research", "academic", "graduate", "undergraduate", "phd"},
                    "intent_patterns": ["education", "research", "career"]
                },
                "professional": {
                    "keywords": {"certification", "training", "skills", "career development", "professional development", "license"},
                    "intent_patterns": ["skill development", "career advancement", "certification"]
                },
                "general": {
                    "keywords": {"education", "learning", "teaching"},
                    "intent_patterns": ["learning", "knowledge"]
                }
            }
        },
        "science": {
            "keywords": {"science", "scientific", "research", "physics", "chemistry", "biology", "experiment"},
            "sub_domains": {
                "physics": {
                    "keywords": {"physics", "quantum", "mechanics", "thermodynamics", "relativity", "particle", "energy", "force"},
                    "intent_patterns": ["research", "theory", "application"]
                },
                "chemistry": {
                    "keywords": {"chemistry", "chemical", "molecular", "reactions", "element", "compound", "periodic", "atom"},
                    "intent_patterns": ["research", "analysis", "application"]
                },
                "biology": {
                    "keywords": {"biology", "bio", "genetics", "ecology", "microbiology", "cell", "organism", "dna", "protein"},
                    "intent_patterns": ["research", "study", "application"]
                },
                "research": {
                    "keywords": {"research", "study", "experiment", "hypothesis", "scientific method", "peer review"},
                    "intent_patterns": ["investigation", "discovery", "analysis"]
                },
                "general": {
                    "keywords": {"science", "scientific"},
                    "intent_patterns": ["knowledge", "understanding"]
                }
            }
        },
        "food": {
            "keywords": {"food", "cooking", "nutrition", "diet", "recipes", "cuisine", "meal", "ingredient"},
            "sub_domains": {
                "recipes": {
                    "keywords": {"recipe", "cooking", "meal", "chef", "kitchen", "instructions", "preparation", "baking"},
                    "intent_patterns": ["preparation", "cooking", "technique"]
                },
                "nutrition": {
                    "keywords": {"nutrition", "calories", "vitamins", "diet", "healthy", "minerals", "macros", "protein", "carbs"},
                    "intent_patterns": ["health", "wellness", "dietary"]
                },
                "diet": {
                    "keywords": {"diet", "weight loss", "keto", "vegan", "organic", "paleo", "intermittent fasting", "low carb"},
                    "intent_patterns": ["weight management", "health", "lifestyle"]
                },
                "general": {
                    "keywords": {"food", "nutrition", "diet", "health"},
                    "intent_patterns": ["knowledge", "health"]
                }
            }
        },
        "sports": {
            "keywords": {"sports", "fitness", "athlete", "game", "tournament", "league", "exercise", "workout"},
            "sub_domains": {
                "training": {
                    "keywords": {"training", "workout", "fitness", "exercise", "gym", "strength", "cardio", "conditioning"},
                    "intent_patterns": ["performance", "improvement", "health"]
                },
                "analytics": {
                    "keywords": {"analytics", "statistics", "performance", "metrics", "data", "tracking", "analysis"},
                    "intent_patterns": ["insights", "optimization", "performance"]
                },
                "general": {
                    "keywords": {"sports", "fitness", "athletics"},
                    "intent_patterns": ["general", "health"]
                }
            }
        }
    }

    DOMAIN_OVERRIDES = {
        "diabetes": "medical_diabetes",
        "sugar": "medical_diabetes",
        "blood sugar": "medical_diabetes",
        "heart": "medical_cardiology",
        "cancer": "medical_oncology",
        "brain": "medical_neurology",
        "python": "technology_programming",
        "javascript": "technology_programming",
        "react": "technology_web_dev",
        "node": "technology_web_dev",
        "ai": "technology_ai_ml",
        "machine learning": "technology_ai_ml",
        "stock": "finance_investing",
        "trading": "finance_trading",
        "crypto": "finance_crypto",
        "bitcoin": "finance_crypto",
    }

    def run(self, user_input: str, default_domain: str = "") -> dict:
        return self.analyze(user_input, default_domain)

    def analyze(self, user_input: str, default_domain: str = "") -> dict:
        self.emit("agent:started", {"agent": "intent_analyzer"})
        self.log_step(f"Analyzing intent: '{user_input}'")

        input_lower = user_input.lower()

        refined_domain = self._check_domain_override(input_lower)
        if refined_domain:
            parts = refined_domain.split("_")
            domain = parts[0]
            sub_domain = parts[1] if len(parts) > 1 else "general"
        else:
            domain = self._extract_domain(input_lower, default_domain)
            sub_domain = self._extract_sub_intent(input_lower, domain)
        
        intent = self._generate_intent(domain, sub_domain, input_lower)
        search_terms = self._generate_search_terms(domain, sub_domain, input_lower)
        user_goal = self._infer_goal(input_lower)

        if sub_domain == "general" and domain == "medical":
            sub_domain = "health"
        elif sub_domain == "general":
            sub_domain = "general_info"
            
        result = {
            "original_input": user_input,
            "primary_domain": domain,
            "sub_domain": sub_domain,
            "refined_domain": f"{domain}_{sub_domain}",
            "intent": intent,
            "user_goal": user_goal,
            "search_terms": search_terms,
            "confidence": self._calculate_confidence(input_lower, domain, sub_domain),
            "depth_level": self._detect_depth_level(input_lower),
            "user_type": self._detect_user_type(input_lower),
        }

        self.log_step(f"Intent: {domain} > {sub_domain}")
        self.log_step(f"Goal: {user_goal}, Confidence: {result['confidence']}%")

        self.emit("intent:analyzed", result)

        return result

    def _check_domain_override(self, input_lower: str) -> Optional[str]:
        for pattern, override in self.DOMAIN_OVERRIDES.items():
            if pattern in input_lower:
                self.log_step(f"Domain override: '{pattern}' → '{override}'")
                return override
        return None

    def _extract_domain(self, input_lower: str, default_domain: str) -> str:
        input_words = self._tokenize(input_lower)
        
        best_domain = default_domain.lower() if default_domain else "general"
        best_score = 0
        
        for domain, config in self.DOMAIN_MAP.items():
            keywords = config.get("keywords", set())
            score = len(input_words & keywords)
            if score > best_score:
                best_score = score
                best_domain = domain
        
        return best_domain

    def _extract_sub_intent(self, input_lower: str, domain: str) -> str:
        if domain not in self.DOMAIN_MAP:
            return "general"
        
        input_words = self._tokenize(input_lower)
        domain_config = self.DOMAIN_MAP[domain]
        sub_domains = domain_config.get("sub_domains", {})
        
        best_sub = "general"
        best_score = 0
        
        for sub, config in sub_domains.items():
            keywords = config.get("keywords", set())
            score = len(input_words & keywords)
            if score > best_score:
                best_score = score
                best_sub = sub
        
        return best_sub

    def _tokenize(self, text: str) -> Set[str]:
        words = set(re.findall(r'\b\w+\b', text.lower()))
        bigrams = set()
        for i in range(len(words) - 1):
            bigram = " ".join(sorted(list(words)[i:i+2]))
            bigrams.add(bigram)
        return words | bigrams

    def _generate_intent(self, domain: str, sub_domain: str, original: str) -> str:
        intent_templates = {
            "medical": {
                "diabetes": "diabetes_management",
                "cardiology": "cardiovascular_health",
                "neurology": "neurological_care",
                "oncology": "cancer_treatment",
                "pediatrics": "child_health",
                "dermatology": "skin_health",
                "general": "medical_knowledge"
            },
            "technology": {
                "programming": "programming_development",
                "ai_ml": "ai_ml_implementation",
                "cybersecurity": "security_protection",
                "cloud": "cloud_infrastructure",
                "web_dev": "web_development",
                "general": "technology_knowledge"
            },
            "finance": {
                "trading": "trading_strategy",
                "investing": "investment_planning",
                "banking": "banking_services",
                "crypto": "cryptocurrency_trading",
                "accounting": "financial_accounting",
                "general": "financial_knowledge"
            },
            "education": {
                "elearning": "online_learning",
                "k12": "k12_education",
                "higher_ed": "higher_education",
                "professional": "professional_development",
                "general": "educational_knowledge"
            },
            "science": {
                "physics": "physics_knowledge",
                "chemistry": "chemistry_knowledge",
                "biology": "biology_knowledge",
                "research": "scientific_research",
                "general": "scientific_knowledge"
            },
            "food": {
                "recipes": "cooking_recipes",
                "nutrition": "nutrition_knowledge",
                "diet": "diet_management",
                "general": "food_knowledge"
            },
            "sports": {
                "training": "sports_training",
                "analytics": "sports_analytics",
                "general": "sports_knowledge"
            }
        }

        return intent_templates.get(domain, {}).get(sub_domain, f"{domain}_{sub_domain}")

    def _generate_search_terms(self, domain: str, sub_domain: str, original: str) -> List[str]:
        terms = []
        
        if sub_domain != "general":
            sub_config = self.DOMAIN_MAP.get(domain, {}).get("sub_domains", {}).get(sub_domain, {})
            sub_keywords = sub_config.get("keywords", set())
            terms.extend(list(sub_keywords)[:5])
        
        original_terms = re.findall(r'\b[a-z]{4,}\b', original)
        terms.extend(original_terms[:5])
        
        return list(dict.fromkeys(terms))[:10]

    def _infer_goal(self, input_lower: str) -> str:
        goals = {
            "dataset": ["dataset", "data", "collection", "records", "logs", "generate", "create"],
            "analysis": ["analysis", "analytics", "insights", "patterns", "analyze"],
            "learning": ["learn", "study", "education", "tutorial", "guide", "understand"],
            "monitoring": ["monitor", "tracking", "watch", "alert", "observe"],
            "research": ["research", "study", "investigation", "paper", "academic"],
            "implementation": ["implement", "build", "develop", "create", "code", "program"]
        }
        
        for goal, keywords in goals.items():
            if any(kw in input_lower for kw in keywords):
                return goal
        
        return "dataset"

    def _calculate_confidence(self, input_lower: str, domain: str, sub_domain: str) -> int:
        input_words = self._tokenize(input_lower)
        
        domain_config = self.DOMAIN_MAP.get(domain, {})
        domain_keywords = domain_config.get("keywords", set())
        domain_score = len(input_words & domain_keywords) / max(len(domain_keywords), 1)
        
        sub_config = domain_config.get("sub_domains", {}).get(sub_domain, {})
        sub_keywords = sub_config.get("keywords", set())
        sub_score = len(input_words & sub_keywords) / max(len(sub_keywords), 1)
        
        if sub_domain == "general":
            confidence = 50 + (domain_score * 50)
        else:
            confidence = (domain_score * 30) + (sub_score * 70)
        
        return max(10, min(100, int(confidence * 100)))

    def _detect_depth_level(self, input_lower: str) -> str:
        clinical_keywords = [
            "clinical", "diagnosis", "treatment protocol", "guideline",
            "pathophysiology", "etiology", "prognosis", "evidence-based",
            "systematic review", "meta-analysis", "research study",
            "hospital", "icu", "surgery", "prescription"
        ]
        
        intermediate_keywords = [
            "learn", "understand", "overview", "introduction",
            "explain", "basic", "how it works", "fundamentals"
        ]
        
        clinical_count = sum(1 for kw in clinical_keywords if kw in input_lower)
        intermediate_count = sum(1 for kw in intermediate_keywords if kw in input_lower)
        
        if clinical_count >= 2 or "research" in input_lower or "study" in input_lower:
            return "clinical"
        elif intermediate_count >= 1 or "learn" in input_lower or "basic" in input_lower:
            return "basic"
        else:
            return "intermediate"

    def _detect_user_type(self, input_lower: str) -> str:
        type_keywords = {
            "researcher": ["research", "study", "paper", "academic", "journal", "publication"],
            "patient": ["patient", "my", "i have", "i am experiencing", "symptoms"],
            "student": ["learn", "study", "course", "class", "homework", "education", "tutorial"],
            "developer": ["code", "program", "implement", "api", "software", "development", "programming"],
            "clinician": ["clinical", "treatment", "patient", "diagnosis", "doctor", "physician"],
        }
        
        best_type = "general"
        best_score = 0
        
        for user_type, keywords in type_keywords.items():
            score = sum(1 for kw in keywords if kw in input_lower)
            if score > best_score:
                best_score = score
                best_type = user_type
        
        return best_type
