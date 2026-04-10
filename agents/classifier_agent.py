"""
Classifier Agent — Topic classification with keyword matching and ML fallback.

Uses a two-tier classification system:
- Tier 1 (fast): Keyword matching for known domains
- Tier 2 (smart): TF-IDF + cosine similarity when keyword coverage is low
"""

from typing import Optional

from .base_agent import BaseAgent


class ClassifierAgent(BaseAgent):
    """
    Classifier Agent — Classifies records into domain-specific categories.
    
    Two-tier approach:
    1. Fast keyword matching for known domains
    2. TF-IDF + cosine similarity fallback when keyword coverage is low
    """
    
    CATEGORIES = {
        "medical": {
            "diagnosis": ["symptoms", "diagnosis", "treatment", "patient", "disease", "diagnosis", "clinical", "symptom", "prognosis", "therapy"],
            "medication": ["drug", "medication", "prescription", "dosage", "pill", "tablet", "capsule", "side effect", "interaction", "pharmaceutical"],
            "anatomy": ["organ", "tissue", "bone", "muscle", "nerve", "brain", "heart", "lung", "liver", "kidney", "cell", "blood"],
            "procedures": ["surgery", "procedure", "operation", "transplant", "biopsy", "imaging", "scan", "x-ray", "mri", "ultrasound"],
            "general": ["health", "medical", "hospital", "doctor", "nurse", "wellness", "prevention", "care"]
        },
        "law": {
            "criminal": ["crime", "arrest", "prison", "jail", "prosecutor", "defense", "verdict", "indictment", "felony", "misdemeanor"],
            "civil": ["contract", "liability", "damages", "tort", "settlement", "plaintiff", "defendant", "injunction", "breach"],
            "corporate": ["incorporation", "merger", "acquisition", "shareholder", "incorporate", "by-laws", "board", "governance", "compliance"],
            "intellectual": ["patent", "trademark", "copyright", "intellectual", "infringement", "licensing", "design", "trade secret"],
            "general": ["legal", "court", "judge", "attorney", "lawyer", "ruling", "statute", "precedent", "case"]
        },
        "finance": {
            "investing": ["stock", "bond", "portfolio", "dividend", "equity", " securities", "trading", "market", "index", "etf"],
            "banking": ["loan", "mortgage", "credit", "deposit", "account", "interest rate", "lending", "borrowing", "collateral"],
            "crypto": ["bitcoin", "cryptocurrency", "blockchain", "wallet", "exchange", "token", "defi", "nft", "ethereum"],
            "accounting": ["revenue", "expense", "profit", "loss", "balance sheet", "income statement", "cash flow", "depreciation"],
            "general": ["financial", "investment", "market", "economy", "economic", "fiscal", "monetary"]
        },
        "education": {
            "curriculum": ["syllabus", "course", "lesson", "assignment", "homework", "quiz", "exam", "grade", "credit", "prerequisite"],
            "pedagogy": ["teaching", "instruction", "learning", "pedagogy", "methodology", "student-centered", "differentiated"],
            "assessment": ["test", "assessment", "evaluation", "rubric", "score", "standard", "benchmark", "proficiency"],
            "administration": ["enrollment", "admission", "tuition", "registration", "transcript", "degree", "diploma", "graduation"],
            "general": ["education", "school", "university", "college", "student", "teacher", "academic", "institution"]
        },
        "ecommerce": {
            "product": ["product", "item", "sku", "inventory", "catalog", "description", "specification", "variant", "attribute"],
            "transaction": ["order", "checkout", "cart", "purchase", "payment", "transaction", "invoice", "receipt", "refund"],
            "customer": ["customer", "review", "rating", "feedback", "support", "account", "profile", "preference"],
            "shipping": ["shipping", "delivery", "tracking", "carrier", "fulfillment", "warehouse", "logistics", "returns"],
            "general": ["ecommerce", "online", "shop", "store", "retail", "marketplace", "merchant"]
        },
        "sports": {
            "gameplay": ["score", "goal", "touchdown", "basket", "run", "match", "game", "play", "quarter", "inning", "period"],
            "teams": ["team", "coach", "player", "roster", "lineup", "squad", "franchise", "club"],
            "training": ["training", "practice", "workout", "drill", "fitness", "conditioning", "rehabilitation"],
            "statistics": ["statistic", "average", "percentage", "record", "ranking", "standing", "performance"],
            "general": ["sports", "athlete", "competition", "league", "tournament", "championship"]
        },
        "technology": {
            "programming": ["code", "function", "variable", "algorithm", "debug", "compile", "syntax", "runtime", "api", "library"],
            "hardware": ["cpu", "processor", "memory", "storage", "gpu", "circuit", "chip", "server", "network", "bandwidth"],
            "software": ["software", "application", "app", "platform", "operating system", "database", "framework"],
            "security": ["security", "encryption", "authentication", "firewall", "vulnerability", "malware", "breach", "authentication"],
            "general": ["technology", "tech", "digital", "computing", "innovation", "system", "data"]
        },
        "science": {
            "biology": ["cell", "organism", "gene", "protein", "dna", "evolution", "ecology", "species", "photosynthesis"],
            "chemistry": ["element", "molecule", "reaction", "compound", "bond", "periodic", "atom", "ion", "catalyst"],
            "physics": ["force", "energy", "mass", "velocity", "quantum", "relativity", "particle", "wave", "field"],
            "research": ["hypothesis", "experiment", "observation", "data", "analysis", "conclusion", "peer review"],
            "general": ["science", "scientific", "research", "study", "laboratory", "analysis"]
        },
        "psychology": {
            "therapy": ["therapy", "counseling", "psychotherapy", "cognitive", "behavioral", "session", "treatment", "intervention"],
            "development": ["development", "childhood", "adolescence", "aging", "milestone", "cognitive", "emotional"],
            "mental_health": ["depression", "anxiety", "disorder", "mental", "psychiatric", "diagnosis", "symptom"],
            "cognition": ["memory", "attention", "perception", "learning", "thinking", "reasoning", "intelligence"],
            "general": ["psychology", "psychological", "behavior", "mind", "brain", "mental", "emotion"]
        },
        "environment": {
            "climate": ["climate", "greenhouse", "emission", "carbon", "temperature", "warming", "pollution", "atmosphere"],
            "wildlife": ["species", "biodiversity", "habitat", "conservation", "endangered", "ecosystem", "wildlife"],
            "sustainability": ["sustainable", "renewable", "recycling", "waste", "conservation", "efficiency", "green"],
            "pollution": ["pollution", "contamination", "toxic", "waste", "degradation", "remediation", "cleanup"],
            "general": ["environment", "environmental", "nature", "conservation", "ecology", "climate"]
        },
        "history": {
            "events": ["war", "battle", "revolution", "independence", "founding", "establishment", "conflict", "treaty"],
            "cultures": ["civilization", "culture", "society", "tribe", "dynasty", "empire", "ancient", "modern"],
            "figures": ["leader", "ruler", "president", "king", "queen", "general", "inventor", "explorer", "pioneer"],
            "periods": ["century", "era", "period", "ancient", "medieval", "colonial", "industrial", "modern"],
            "general": ["history", "historical", "past", "historical", "heritage", "legacy", "origins"]
        },
        "food": {
            "recipes": ["recipe", "ingredient", "cook", "bake", "preparation", "instruction", "directions", "serve"],
            "nutrition": ["nutrition", "calorie", "vitamin", "mineral", "protein", "carbohydrate", "fiber", "diet"],
            "cuisine": ["cuisine", "italian", "chinese", "mexican", "french", "japanese", "indian", "thai"],
            "preparation": ["chop", "slice", "dice", "saute", "grill", "roast", "boil", "steam", "fry"],
            "general": ["food", "cooking", "meal", "dish", "cuisine", "culinary", "gastronomy"]
        },
        "travel": {
            "destinations": ["destination", "country", "city", "island", "beach", "mountain", "attraction", "landmark"],
            "planning": ["itinerary", "booking", "reservation", "visa", "passport", "schedule", "plan", "arrange"],
            "accommodation": ["hotel", "resort", "hostel", "accommodation", "room", "suite", "check-in", "checkout"],
            "activities": ["tour", "excursion", "adventure", "sightseeing", "hiking", "diving", "skiing", "golf"],
            "general": ["travel", "tourism", "trip", "vacation", "journey", "explore", "destination"]
        }
    }

    def run(self, items: list[dict], domain: str) -> list[dict]:
        """
        Classify items into domain-specific categories.
        
        Args:
            items: List of record dictionaries
            domain: Domain being processed
            
        Returns:
            List of items with added category field
        """
        return self.classify(items, domain)

    def classify(self, items: list[dict], domain: str) -> list[dict]:
        """
        Classify items using keyword matching with ML fallback.
        
        Args:
            items: List of record dictionaries
            domain: Domain being processed
            
        Returns:
            Items with category and confidence fields
        """
        self.emit("agent:started", {"agent": "classifier", "domain": domain})
        self.log_step(f"Classifying {len(items)} records...")
        
        domain_lower = domain.lower()
        
        classified = []
        for item in items:
            result = self._keyword_classify(item, domain_lower)
            classified.append(result)
        
        general_count = sum(1 for r in classified if r.get("category") == "general")
        general_ratio = general_count / max(len(classified), 1)
        
        self.log_step(
            f"Keyword classification: {len(classified)} records, "
            f"{general_ratio*100:.1f}% general category"
        )
        
        if general_ratio > 0.4:
            self.log_step("Low keyword coverage — activating TF-IDF classifier")
            classified = self._tfidf_classify(items, domain_lower, classified)
        
        category_counts = {}
        for item in classified:
            cat = item.get("category", "general")
            category_counts[cat] = category_counts.get(cat, 0) + 1
        
        self.log_step(f"Classification complete: {len(category_counts)} categories")
        for cat, count in sorted(category_counts.items(), key=lambda x: -x[1])[:5]:
            self.log_step(f"  - {cat}: {count} records")
        
        self.emit("classification:completed", {
            "domain": domain,
            "count": len(items),
            "categories": category_counts
        })
        self.emit("agent:completed", {"agent": "classifier", "categories": len(category_counts)})
        
        return classified

    def _keyword_classify(self, item: dict, domain: str) -> dict:
        """
        Classify a single item using keyword matching.
        
        Args:
            item: Record dictionary
            domain: Domain name
            
        Returns:
            Item with category and confidence fields
        """
        text = (item.get("text", "") + " " + item.get("source", "")).lower()
        
        categories = self.CATEGORIES.get(domain, self.CATEGORIES.get("technology", {}))
        
        if not categories:
            item["category"] = "general"
            item["confidence"] = 0.5
            return item
        
        best_category = "general"
        best_score = 0
        
        for category, keywords in categories.items():
            if category == "general":
                continue
            
            matches = sum(1 for kw in keywords if kw.lower() in text)
            
            if matches > 0:
                score = matches / len(keywords)
                if score > best_score:
                    best_score = score
                    best_category = category
        
        item["category"] = best_category
        item["confidence"] = round(best_score * 0.9 + 0.1, 3)
        
        return item

    def _tfidf_classify(
        self,
        items: list[dict],
        domain: str,
        partial_results: list[dict]
    ) -> list[dict]:
        """
        TF-IDF + cosine similarity classification fallback.
        
        Args:
            items: List of record dictionaries
            domain: Domain being processed
            partial_results: Keyword classification results
            
        Returns:
            Items with refined category assignments
        """
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
        except ImportError:
            self.log_step("scikit-learn not available, using keyword results", level="warning")
            return partial_results
        
        categories = self.CATEGORIES.get(domain, {})
        
        if not categories:
            return partial_results
        
        category_names = list(categories.keys())
        prototypes = []
        
        for cat_name in category_names:
            keywords = categories.get(cat_name, [])
            proto_text = " ".join(keywords * 3)
            prototypes.append(proto_text)
        
        texts = [item.get("text", "")[:5000] for item in items]
        
        all_texts = prototypes + texts
        
        try:
            vectorizer = TfidfVectorizer(
                stop_words="english",
                max_features=5000,
                ngram_range=(1, 2)
            )
            tfidf = vectorizer.fit_transform(all_texts)
            
            proto_vecs = tfidf[:len(prototypes)]
            text_vecs = tfidf[len(prototypes):]
            
            sims = cosine_similarity(text_vecs, proto_vecs)
            
            for i, item in enumerate(items):
                best_idx = sims[i].argmax()
                best_score = sims[i][best_idx]
                
                if best_score > 0.05:
                    item["category"] = category_names[best_idx]
                    item["confidence"] = round(float(best_score), 3)
                else:
                    item["category"] = "general"
                    item["confidence"] = round(float(best_score) + 0.1, 3)
        
        except Exception as e:
            self.log_step(f"TF-IDF classification failed: {e}", level="warning")
        
        return items

    def get_domain_categories(self, domain: str) -> dict:
        """
        Get category definitions for a domain.
        
        Args:
            domain: Domain name
            
        Returns:
            Dictionary of category names to keywords
        """
        return self.CATEGORIES.get(domain.lower(), {})
