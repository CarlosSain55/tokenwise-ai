"""Context ranking: BM25 alone, or a hybrid of BM25 and embedding similarity.

Hybrid ranking finds blocks that answer the query without sharing its words
(e.g. "async functions" -> "event loops schedule coroutines").
"""

from dataclasses import replace
from typing import Literal

from app.engine.bm25 import RankedContext, rank_contexts
from app.engine.semantic import Embedder, get_embedder

RankingMode = Literal["auto", "lexical", "hybrid"]
RankingMethod = Literal["lexical", "hybrid"]

# Cosine values below this are treated as "no semantic signal" when blending.
_SEMANTIC_FLOOR = 0.5
_SEMANTIC_WEIGHT = 0.5


def rank(
    query: str,
    contexts: list[str],
    *,
    mode: RankingMode = "auto",
    relevance_threshold: float = 0.62,
    embedder: Embedder | None = None,
) -> tuple[list[RankedContext], RankingMethod]:
    """Rank contexts and report which method was actually used."""
    lexical = rank_contexts(query, contexts)
    if mode == "lexical" or not contexts or not query.strip():
        return lexical, "lexical"

    embedder = embedder or get_embedder()
    if embedder is None:
        if mode == "hybrid":
            raise ValueError("Semantic ranking is not available on this server.")
        return lexical, "lexical"

    similarities = embedder.similarities(query, contexts)
    max_bm25 = max((item.bm25_score for item in lexical), default=0.0) or 1.0

    blended: list[RankedContext] = []
    for item in lexical:
        cosine = similarities[item.index]
        semantic_part = max(0.0, (cosine - _SEMANTIC_FLOOR) / (1 - _SEMANTIC_FLOOR))
        lexical_part = item.bm25_score / max_bm25
        score = (1 - _SEMANTIC_WEIGHT) * lexical_part + _SEMANTIC_WEIGHT * semantic_part
        blended.append(
            replace(
                item,
                score=round(score, 6),
                semantic_score=round(cosine, 4),
                relevant=item.bm25_score > 0 or cosine >= relevance_threshold,
            )
        )

    return sorted(blended, key=lambda item: (-item.score, item.index)), "hybrid"
