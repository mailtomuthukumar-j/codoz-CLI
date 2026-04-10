"""
Vector Store Tool — ChromaDB ingestion.

Ingests records into ChromaDB vector database for similarity search.
Supports cosine distance metric and persistent storage.
"""

from typing import Optional
from pathlib import Path
import sys as _sys

_sys.path.insert(0, str(Path(__file__).parent.parent))
from core.user_config import USER_CHROMA_PATH


def vector_store(
    records: list[dict],
    collection_name: str,
    job_id: str,
    persist_path: str = None
) -> dict:
    """
    Ingest records into ChromaDB vector store.
    
    Args:
        records: List of record dictionaries with content, domain, etc.
        collection_name: Name of the ChromaDB collection
        job_id: Job identifier for record IDs
        persist_path: Path for persistent ChromaDB storage (defaults to user-specific path)
        
    Returns:
        Dictionary with ingestion statistics
    """
    if not records:
        return {"collection": collection_name, "ingested": 0, "total_in_collection": 0}
    
    if persist_path is None:
        persist_path = str(USER_CHROMA_PATH)
    
    try:
        import chromadb
    except ImportError:
        print("[vector_store] chromadb not installed")
        print("Install with: pip install chromadb")
        return {"error": "chromadb not installed"}
    
    try:
        client = chromadb.PersistentClient(path=persist_path)
    except Exception as e:
        print(f"[vector_store] Failed to create ChromaDB client: {e}")
        return {"error": str(e)}
    
    try:
        collection = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    except Exception as e:
        print(f"[vector_store] Failed to create collection: {e}")
        return {"error": str(e)}
    
    texts = [r.get("content", "") for r in records]
    ids = [f"{job_id[:8]}_{r.get('id', i)}" for i, r in enumerate(records)]
    
    metadatas = []
    for r in records:
        meta = {
            "domain": r.get("domain", ""),
            "category": r.get("category", "general"),
            "quality": str(r.get("quality", 0)),
            "job_id": job_id
        }
        if "source" in r:
            meta["source"] = r["source"]
        if "topic" in r:
            meta["topic"] = r["topic"]
        metadatas.append(meta)
    
    try:
        from .embedder import embedder
        embeddings = embedder(texts)
    except ImportError:
        print("[vector_store] Using random embeddings (embedder unavailable)")
        import random
        dim = 384
        embeddings = [[random.random() - 0.5 for _ in range(dim)] for _ in texts]
    
    batch_size = 500
    total_ingested = 0
    
    for i in range(0, len(records), batch_size):
        batch_texts = texts[i:i + batch_size]
        batch_ids = ids[i:i + batch_size]
        batch_embeddings = embeddings[i:i + batch_size]
        batch_metadatas = metadatas[i:i + batch_size]
        
        try:
            collection.upsert(
                ids=batch_ids,
                documents=batch_texts,
                embeddings=batch_embeddings,
                metadatas=batch_metadatas
            )
            total_ingested += len(batch_texts)
        except Exception as e:
            print(f"[vector_store] Batch upsert failed: {e}")
    
    return {
        "collection": collection_name,
        "ingested": total_ingested,
        "total_in_collection": collection.count()
    }


def query_vector_store(
    collection_name: str,
    query_texts: list[str],
    n_results: int = 5,
    where_filter: dict = None,
    persist_path: str = None
) -> dict:
    """
    Query the vector store for similar records.
    
    Args:
        collection_name: Name of the collection to query
        query_texts: List of query text strings
        n_results: Number of results to return per query
        where_filter: Optional metadata filter
        persist_path: Path to persistent ChromaDB storage (defaults to user-specific path)
        
    Returns:
        Query results with documents, distances, and metadata
    """
    if persist_path is None:
        persist_path = str(USER_CHROMA_PATH)
    
    try:
        import chromadb
    except ImportError:
        print("[vector_store] chromadb not installed")
        return {"error": "chromadb not installed"}
    
    try:
        client = chromadb.PersistentClient(path=persist_path)
        collection = client.get_collection(name=collection_name)
    except Exception as e:
        print(f"[vector_store] Failed to get collection: {e}")
        return {"error": str(e)}
    
    try:
        from .embedder import embedder
        query_embeddings = embedder(query_texts)
    except ImportError:
        return {"error": "embedder not available"}
    
    try:
        results = collection.query(
            query_embeddings=query_embeddings,
            n_results=n_results,
            where=where_filter
        )
        return {
            "documents": results.get("documents", []),
            "distances": results.get("distances", []),
            "metadatas": results.get("metadatas", []),
            "ids": results.get("ids", [])
        }
    except Exception as e:
        print(f"[vector_store] Query failed: {e}")
        return {"error": str(e)}


def delete_collection(collection_name: str, persist_path: str = None) -> bool:
    """
    Delete a collection from the vector store.
    
    Args:
        collection_name: Name of the collection to delete
        persist_path: Path to persistent ChromaDB storage (defaults to user-specific path)
        
    Returns:
        True if deleted successfully
    """
    if persist_path is None:
        persist_path = str(USER_CHROMA_PATH)
    
    try:
        import chromadb
        client = chromadb.PersistentClient(path=persist_path)
        client.delete_collection(name=collection_name)
        return True
    except Exception as e:
        print(f"[vector_store] Failed to delete collection: {e}")
        return False
