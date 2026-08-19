"""
Thin wrapper around Chroma so the rest of the app never touches the vector
store directly. If you swap vector DBs later, this is the only file that changes.
"""

import chromadb
from sentence_transformers import SentenceTransformer

from src import config

_embedder = None
_collection = None


def _get_embedder():
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(config.EMBEDDING_MODEL)
    return _embedder


def _get_collection():
    global _collection
    if _collection is None:
        client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
        _collection = client.get_or_create_collection(name=config.COLLECTION_NAME)
    return _collection


def retrieve(query: str, top_k: int = None):
    """
    Return a list of dicts: [{text, chapter, page, source_file, distance}, ...]
    sorted by relevance (closest first).
    """
    top_k = top_k or config.TOP_K
    embedder = _get_embedder()
    collection = _get_collection()

    if collection.count() == 0:
        return []

    query_embedding = embedder.encode([query]).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=min(top_k, collection.count()),
    )

    hits = []
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    for doc, meta, dist in zip(docs, metas, dists):
        hits.append(
            {
                "text": doc,
                "chapter": meta.get("chapter", "unknown"),
                "page": meta.get("page", "?"),
                "source_file": meta.get("source_file", "unknown"),
                "distance": dist,
            }
        )
    return hits


def list_indexed_sources():
    """
    Returns a summary of everything currently in the knowledge base:
    [{chapter, source_file, chunk_count, page_min, page_max}, ...]
    sorted by chapter name. Used to show the user what they can actually
    ask questions about, rather than them having to guess.
    """
    collection = _get_collection()
    if collection.count() == 0:
        return []

    # Chroma's .get() with no filter returns everything in the collection.
    all_items = collection.get(include=["metadatas"])
    metadatas = all_items.get("metadatas", [])

    by_chapter = {}
    for meta in metadatas:
        chapter = meta.get("chapter", "unknown")
        page = meta.get("page")
        source_file = meta.get("source_file", "unknown")

        if chapter not in by_chapter:
            by_chapter[chapter] = {
                "chapter": chapter,
                "source_file": source_file,
                "chunk_count": 0,
                "page_min": page,
                "page_max": page,
            }

        entry = by_chapter[chapter]
        entry["chunk_count"] += 1
        if isinstance(page, int):
            if entry["page_min"] is None or page < entry["page_min"]:
                entry["page_min"] = page
            if entry["page_max"] is None or page > entry["page_max"]:
                entry["page_max"] = page

    sources = sorted(by_chapter.values(), key=lambda s: s["chapter"])
    return sources
