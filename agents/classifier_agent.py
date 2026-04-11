"""
Classifier Agent — Domain-specific classification with proper types.

Proper classification types for knowledge datasets.
"""

import re
from typing import Optional

from .base_agent import BaseAgent


class ClassifierAgent(BaseAgent):
    """
    Classifier Agent — Knowledge classification into proper categories.
    """

    CATEGORIES = {
        "medical": {
            "drug_info": [
                "medication", "prescription", "dosage", "side effect", "interaction",
                "drug", "pill", "tablet", "capsule", "generic", "brand", "fda",
                "approved", "treatment", "therapy", "clinical", "patient"
            ],
            "drug_list": [
                "list of drugs", "medications available", "prescription names",
                "commonly prescribed", "top medications", "drug options"
            ],
            "medical_article": [
                "study", "research", "analysis", "findings", "conclusion",
                "evidence", "scientific", "clinical trial", "hypothesis"
            ],
            "symptom_info": [
                "symptoms", "signs", "diagnosis", "patient presentation",
                "clinical features", "indicators", "warning signs"
            ],
            "treatment_info": [
                "treatment", "therapy", "procedure", "management", "care plan",
                "intervention", "recovery", "prognosis", "outcomes"
            ]
        },
        "law": {
            "criminal_law": [
                "crime", "arrest", "prosecution", "defense", "verdict", "indictment",
                "felony", "misdemeanor", "incarceration", "bail", "trial"
            ],
            "civil_law": [
                "contract", "liability", "damages", "tort", "settlement",
                "plaintiff", "defendant", "injunction", "breach", "dispute"
            ],
            "corporate_law": [
                "incorporation", "merger", "acquisition", "shareholder", "governance",
                "compliance", "by-laws", "board", "officers", "securities"
            ],
            "legal_case": [
                "court", "judge", "ruling", "precedent", "statute", "verdict",
                "appeal", "hearing", "motion", "litigation"
            ]
        },
        "finance": {
            "investment": [
                "stock", "bond", "portfolio", "dividend", "equity", "securities",
                "trading", "market", "index", "etf", "mutual fund", "investment"
            ],
            "banking": [
                "loan", "mortgage", "credit", "deposit", "account", "interest",
                "lending", "borrowing", "collateral", "creditor", "debt"
            ],
            "cryptocurrency": [
                "bitcoin", "cryptocurrency", "blockchain", "wallet", "exchange",
                "token", "defi", "nft", "ethereum", "crypto", "mining"
            ],
            "accounting": [
                "revenue", "expense", "profit", "loss", "balance sheet",
                "income statement", "cash flow", "depreciation", "assets", "liabilities"
            ]
        },
        "technology": {
            "programming": [
                "code", "function", "variable", "algorithm", "debug", "compile",
                "syntax", "runtime", "api", "library", "framework", "software"
            ],
            "hardware": [
                "cpu", "processor", "memory", "storage", "gpu", "circuit", "chip",
                "server", "network", "bandwidth", "hardware", "components"
            ],
            "software": [
                "application", "app", "platform", "operating system", "database",
                "framework", "software", "system", "integration", "deployment"
            ],
            "cybersecurity": [
                "security", "encryption", "authentication", "firewall", "vulnerability",
                "malware", "breach", "threat", "protection", "security"
            ],
            "ai_ml": [
                "machine learning", "neural network", "deep learning", "model",
                "training", "algorithm", "prediction", "classification", "ai", "ml"
            ]
        },
        "science": {
            "biology": [
                "cell", "organism", "gene", "protein", "dna", "evolution", "ecology",
                "species", "photosynthesis", "biology", "organ", "tissue"
            ],
            "chemistry": [
                "element", "molecule", "reaction", "compound", "bond", "periodic",
                "atom", "ion", "catalyst", "chemistry", "molecular"
            ],
            "physics": [
                "force", "energy", "mass", "velocity", "quantum", "relativity",
                "particle", "wave", "field", "physics", "mechanics"
            ],
            "research": [
                "hypothesis", "experiment", "observation", "data", "analysis",
                "conclusion", "peer review", "study", "research", "scientific"
            ]
        },
        "education": {
            "curriculum": [
                "syllabus", "course", "lesson", "assignment", "homework", "quiz",
                "exam", "grade", "credit", "prerequisite", "curriculum"
            ],
            "pedagogy": [
                "teaching", "instruction", "learning", "pedagogy", "methodology",
                "educational", "student-centered", "instructional"
            ],
            "assessment": [
                "test", "assessment", "evaluation", "rubric", "score", "standard",
                "benchmark", "proficiency", "measurement"
            ]
        },
        "psychology": {
            "therapy": [
                "therapy", "counseling", "psychotherapy", "cognitive", "behavioral",
                "session", "treatment", "intervention", "therapist"
            ],
            "mental_health": [
                "depression", "anxiety", "disorder", "mental", "psychiatric",
                "diagnosis", "symptom", "mental health", "psychology"
            ],
            "development": [
                "development", "childhood", "adolescence", "aging", "milestone",
                "cognitive", "emotional", "growth", "stages"
            ]
        },
        "environment": {
            "climate": [
                "climate", "greenhouse", "emission", "carbon", "temperature", "warming",
                "pollution", "atmosphere", "climate change"
            ],
            "wildlife": [
                "species", "biodiversity", "habitat", "conservation", "endangered",
                "ecosystem", "wildlife", "animal", "extinction"
            ],
            "sustainability": [
                "sustainable", "renewable", "recycling", "waste", "conservation",
                "efficiency", "green", "eco-friendly"
            ]
        },
        "food": {
            "recipes": [
                "recipe", "ingredient", "cook", "bake", "preparation", "instruction",
                "directions", "serve", "kitchen", "culinary"
            ],
            "nutrition": [
                "nutrition", "calorie", "vitamin", "mineral", "protein", "carbohydrate",
                "fiber", "diet", "healthy", "dietary"
            ],
            "health_food": [
                "health", "benefit", "nutritious", "wholesome", "organic",
                "natural", "superfood", "wellness"
            ]
        }
    }

    DEFAULT_CATEGORIES = [
        "article", "information", "guide", "tutorial", "explanation",
        "overview", "introduction", "reference", "knowledge"
    ]

    def run(self, items: list[dict], domain: str) -> list[dict]:
        return self.classify(items, domain)

    def classify(self, items: list[dict], domain: str) -> list[dict]:
        self.emit("agent:started", {"agent": "classifier", "domain": domain})
        self.log_step(f"Classifying {len(items)} records...")

        domain_lower = domain.lower()
        categories = self.CATEGORIES.get(domain_lower, {})

        classified = []
        for item in items:
            result = self._classify_item(item, domain_lower, categories)
            classified.append(result)

        category_counts = {}
        for item in classified:
            cat = item.get("category", "information")
            category_counts[cat] = category_counts.get(cat, 0) + 1

        self.log_step(f"Classification complete: {len(category_counts)} categories")
        for cat, count in sorted(category_counts.items(), key=lambda x: -x[1])[:5]:
            self.log_step(f"  - {cat}: {count} records")

        self.emit("classification:completed", {
            "domain": domain,
            "count": len(items),
            "categories": category_counts
        })

        return classified

    def _classify_item(self, item: dict, domain: str, categories: dict) -> dict:
        text = (item.get("text", "") + " " + item.get("source", "")).lower()
        
        best_category = "information"
        best_score = 0

        for category, keywords in categories.items():
            if not keywords:
                continue

            matches = sum(1 for kw in keywords if kw.lower() in text)
            
            if matches > 0:
                score = matches / len(keywords)
                if score > best_score:
                    best_score = score
                    best_category = category

        if best_score < 0.02:
            best_category = self._infer_category(text, domain)

        item["category"] = best_category
        item["type"] = best_category
        
        return item

    def _infer_category(self, text: str, domain: str) -> str:
        text_lower = text.lower()
        
        patterns = {
            "guide": r"\b(how to|step by step|tutorial|guide|learn|instructions?)\b",
            "explanation": r"\b(what is|meaning|definition|explained|understanding)\b",
            "comparison": r"\b(difference between|compared to|versus|vs|advantages?)\b",
            "review": r"\b(review|opinion|pros and cons|rating|best)\b",
            "reference": r"\b(list|collection|directory|comprehensive|complete)\b"
        }

        for category, pattern in patterns.items():
            if re.search(pattern, text_lower):
                return category

        return "information"

    def get_categories(self, domain: str) -> list:
        categories = self.CATEGORIES.get(domain.lower(), {})
        return list(categories.keys())
