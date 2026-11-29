"""Okapi BM25 relevance ranking.

The optimizer uses it to score each sentence of a prompt against the prompt's main
instruction (see ``relevance``): a sentence sharing no content words with the
instruction is a candidate for "possibly off-topic".
"""

import math
from collections import Counter
from dataclasses import dataclass

from app.engine.text import relevance_terms

__all__ = ["MAX_DOCUMENTS", "RankedDocument", "rank_documents"]

MAX_DOCUMENTS = 500


@dataclass(frozen=True)
class RankedDocument:
    """A document and its BM25 score against the query (0 = no shared content word)."""

    index: int
    score: float
    text: str


def rank_documents(
    query: str,
    documents: list[str],
    k1: float = 1.5,
    b: float = 0.75,
) -> list[RankedDocument]:
    """Rank documents by Okapi BM25 over stemmed content words, best first.

    Ties keep the original order.
    """
    if not 0 <= b <= 1:
        raise ValueError("b must be between 0 and 1")
    if k1 <= 0:
        raise ValueError("k1 must be positive")
    if len(documents) > MAX_DOCUMENTS:
        raise ValueError(f"Maximum {MAX_DOCUMENTS} documents allowed")
    if not documents:
        return []

    query_terms = set(relevance_terms(query))
    terms = [relevance_terms(document) for document in documents]
    count = len(terms)

    avg_length = sum(len(doc) for doc in terms) / count
    document_frequency: Counter[str] = Counter()
    for doc in terms:
        document_frequency.update(set(doc))

    results: list[RankedDocument] = []
    for index, doc in enumerate(terms):
        frequencies = Counter(doc)
        length_ratio = len(doc) / avg_length if avg_length > 0 else 0
        score = 0.0
        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if frequency == 0:
                continue
            df = document_frequency[term]
            idf = math.log(1 + (count - df + 0.5) / (df + 0.5))
            normalization = frequency + k1 * (1 - b + b * length_ratio)
            score += idf * (frequency * (k1 + 1) / normalization)
        results.append(RankedDocument(index=index, score=round(score, 6), text=documents[index]))

    return sorted(results, key=lambda item: (-item.score, item.index))
