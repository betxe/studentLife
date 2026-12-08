"""Recuperación híbrida: BM25 + vectores Chroma, fusionados con Reciprocal Rank Fusion."""

from __future__ import annotations

from collections import defaultdict

from app.rag.index_store import RagStore

RRF_K = 60
CANDIDATES_PER_LIST = 20
DEFAULT_TOP_K = 6


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] += 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: -item[1])


def retrieve(store: RagStore, query: str, top_k: int = DEFAULT_TOP_K) -> list[dict]:
    """Devuelve los `top_k` chunks más relevantes, con su puntuación RRF en metadata de trabajo."""
    dense = store.dense_ids(query, k=CANDIDATES_PER_LIST)
    lexical = store.bm25_ids(query, k=CANDIDATES_PER_LIST)
    fused = reciprocal_rank_fusion([dense, lexical])

    results = []
    for doc_id, score in fused[:top_k]:
        chunk = store.chunks_by_id[doc_id]
        results.append({
            "id": chunk["id"],
            "text": chunk["text"],
            "metadata": chunk["metadata"],
            "rrf_score": round(score, 6),
        })
    return results
