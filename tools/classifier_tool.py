"""
Classifier Tool — Sklearn-based TF-IDF classification utilities.

Provides ML-based text classification using TF-IDF vectorization
and cosine similarity for fallback classification.
"""

from typing import Optional


def tfidf_classify(
    texts: list[str],
    category_prototypes: dict[str, list[str]],
    threshold: float = 0.05
) -> list[dict]:
    """
    Classify texts using TF-IDF + cosine similarity.
    
    Args:
        texts: List of text strings to classify
        category_prototypes: Dict mapping category names to keyword lists
        threshold: Minimum similarity threshold
        
    Returns:
        List of dicts with category and confidence
    """
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        return [{"category": "general", "confidence": 0.0} for _ in texts]
    
    category_names = list(category_prototypes.keys())
    prototypes = [" ".join(category_prototypes[cat] * 3) for cat in category_names]
    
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
        
        results = []
        for i, text in enumerate(texts):
            best_idx = sims[i].argmax()
            best_score = sims[i][best_idx]
            
            if best_score > threshold:
                results.append({
                    "category": category_names[best_idx],
                    "confidence": round(float(best_score), 3)
                })
            else:
                results.append({
                    "category": "general",
                    "confidence": round(float(best_score) + 0.1, 3)
                })
        
        return results
        
    except Exception:
        return [{"category": "general", "confidence": 0.5} for _ in texts]


def keyword_classify(
    text: str,
    category_keywords: dict[str, list[str]]
) -> dict:
    """
    Classify text using keyword matching.
    
    Args:
        text: Text to classify (lowercase)
        category_keywords: Dict mapping categories to keywords
        
    Returns:
        Dict with best category and match score
    """
    text_lower = text.lower()
    
    best_category = "general"
    best_score = 0.0
    
    for category, keywords in category_keywords.items():
        if category == "general":
            continue
        
        matches = sum(1 for kw in keywords if kw.lower() in text_lower)
        
        if matches > 0:
            score = matches / len(keywords)
            if score > best_score:
                best_score = score
                best_category = category
    
    return {
        "category": best_category,
        "confidence": round(best_score * 0.9 + 0.1, 3)
    }
