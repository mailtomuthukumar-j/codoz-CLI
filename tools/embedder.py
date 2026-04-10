"""
Embedder Tool — Sentence transformer embeddings.

Uses sentence-transformers to generate vector embeddings for text.
Model is cached globally to avoid reloading on each call.
"""

from typing import Optional


_model_cache: Optional[object] = None
_model_name = "all-MiniLM-L6-v2"


def embedder(texts: list[str], model_name: str = None) -> list[list[float]]:
    """
    Generate embeddings for a list of text strings.
    
    Args:
        texts: List of text strings to embed
        model_name: Optional model name override (default: all-MiniLM-L6-v2)
        
    Returns:
        List of embedding vectors (list of floats)
    """
    global _model_cache
    
    if not texts:
        return []
    
    model_to_use = model_name or _model_name
    
    if _model_cache is None or getattr(_model_cache, '_model_name', None) != model_to_use:
        try:
            from sentence_transformers import SentenceTransformer
            _model_cache = SentenceTransformer(model_to_use)
            _model_cache._model_name = model_to_use
        except ImportError:
            print("[embedder] sentence-transformers not installed")
            print("Install with: pip install sentence-transformers")
            return [[0.0] * 384 for _ in texts]
    
    try:
        embeddings = _model_cache.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            convert_to_numpy=True
        )
        return embeddings.tolist()
    except Exception as e:
        print(f"[embedder] Encoding failed: {e}")
        return [[0.0] * 384 for _ in texts]


def get_embedding_dim(model_name: str = None) -> int:
    """
    Get the embedding dimension for a model.
    
    Args:
        model_name: Optional model name (default: all-MiniLM-L6-v2)
        
    Returns:
        Embedding dimension (384 for all-MiniLM-L6-v2)
    """
    return 384


def clear_model_cache() -> None:
    """Clear the cached model to free memory."""
    global _model_cache
    _model_cache = None
