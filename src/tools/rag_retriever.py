import os
import re
from typing import List

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MANUAL_PATH = os.path.join(BASE_DIR, "data", "appliance_manuals.txt")
CHROMA_DIR = os.path.join(BASE_DIR, "data", "chroma_db")

try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

_COLLECTION = None


def _load_manual_chunks() -> List[str]:
    if not os.path.exists(MANUAL_PATH):
        return []
    with open(MANUAL_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    sections = re.split(r'(=== .+ ===)', content)
    chunks: List[str] = []
    for i in range(1, len(sections), 2):
        header = sections[i].strip()
        body = sections[i + 1].strip() if i + 1 < len(sections) else ""
        chunks.append(f"{header}\n{body}")
    return chunks


def _get_chroma_collection():
    """Initializes or loads the persistent ChromaDB vector store in data/chroma_db/."""
    global _COLLECTION
    if _COLLECTION is not None:
        return _COLLECTION
    if not CHROMA_AVAILABLE:
        return None

    os.makedirs(CHROMA_DIR, exist_ok=True)
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = client.get_or_create_collection(name="appliance_manuals")

    chunks = _load_manual_chunks()
    if chunks and collection.count() < len(chunks):
        ids = [f"manual_{i}" for i in range(len(chunks))]
        collection.upsert(documents=chunks, ids=ids)

    _COLLECTION = collection
    return _COLLECTION


def retrieve_manual_context_with_confidence(
    query: str, category: str = "", top_k: int = 2, max_distance: float = 0.95
):
    """
    Semantic RAG retriever with a Strict Grounding Confidence Gate.
    Returns (context_text, is_grounded, best_distance).
    ChromaDB L2 distance: lower = closer match. Chunks above max_distance are rejected.
    """
    search_query = f"{category} {query}".strip()

    if CHROMA_AVAILABLE:
        try:
            collection = _get_chroma_collection()
            if collection is not None and collection.count() > 0:
                results = collection.query(
                    query_texts=[search_query],
                    n_results=min(top_k, collection.count()),
                    include=["documents", "distances"]
                )
                docs = results.get("documents", [[]])[0]
                dists = results.get("distances", [[]])[0]
                if docs and dists:
                    best_dist = min(dists)
                    grounded_docs = [d for d, dist in zip(docs, dists) if dist <= max_distance]
                    if grounded_docs:
                        return "\n\n".join(grounded_docs), True, round(best_dist, 4)
                    return "", False, round(best_dist, 4)
        except Exception:
            pass

    # Keyword fallback
    chunks = _load_manual_chunks()
    search_terms = set(re.findall(r'\w+', search_query.lower()))
    scored = []
    for chunk in chunks:
        chunk_lower = chunk.lower()
        score = sum(1 for term in search_terms if len(term) > 2 and term in chunk_lower)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored:
        return "\n\n".join(c for _, c in scored[:top_k]), True, None
    return "", False, None


def retrieve_manual_context(query: str, category: str = "", top_k: int = 2) -> str:
    """Backwards-compatible wrapper returning only the context string."""
    context, _, _ = retrieve_manual_context_with_confidence(query, category=category, top_k=top_k)
    return context
