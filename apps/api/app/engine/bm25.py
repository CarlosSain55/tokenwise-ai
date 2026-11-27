"""BM25 lexical relevance ranking for HACO."""

import math
from collections import Counter
from dataclasses import dataclass

from app.engine.text import detect_corpus_language, ms_vocabulary, relevance_terms, tokenize

__all__ = ["MAX_CONTEXTS", "RankedContext", "rank_contexts", "tokenize"]

MAX_CONTEXTS = 500


@dataclass(frozen=True)
class RankedContext:
    """Context ranked by relevance to the user query.

    ``score`` is the ranking score (BM25, or a hybrid when semantics are enabled).
    ``relevant`` says whether the block may be selected as optional context.
    """

    index: int
    score: float
    text: str
    bm25_score: float = 0.0
    semantic_score: float | None = None
    relevant: bool = False


def rank_contexts(
    query: str,
    contexts: list[str],
    k1: float = 1.5,
    b: float = 0.75,
) -> list[RankedContext]:
    """Rank context blocks using Okapi BM25 over stemmed content words."""
    if not 0 <= b <= 1:
        raise ValueError("b must be between 0 and 1")
    if k1 <= 0:
        raise ValueError("k1 must be positive")
    if len(contexts) > MAX_CONTEXTS:
        raise ValueError(f"Maximum {MAX_CONTEXTS} context blocks allowed")

    language = detect_corpus_language(query, contexts)
    # Malay: the searched text itself decides ambiguous roots (memakan -> makan).
    vocabulary = ms_vocabulary(query + " " + " ".join(contexts)) if language == "ms" else None
    query_terms = set(relevance_terms(query, language, vocabulary))
    documents = [relevance_terms(context, language, vocabulary) for context in contexts]
    count = len(documents)
    if count == 0:
        return []

    avg_length = sum(len(doc) for doc in documents) / count
    document_frequency: Counter[str] = Counter()
    for document in documents:
        document_frequency.update(set(document))

    results: list[RankedContext] = []
    for index, document in enumerate(documents):
        frequencies = Counter(document)
        length_ratio = len(document) / avg_length if avg_length > 0 else 0
        score = 0.0
        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if frequency == 0:
                continue
            df = document_frequency[term]
            idf = math.log(1 + (count - df + 0.5) / (df + 0.5))
            normalization = frequency + k1 * (1 - b + b * length_ratio)
            score += idf * (frequency * (k1 + 1) / normalization)

        score = round(score, 6)
        results.append(
            RankedContext(
                index=index,
                score=score,
                text=contexts[index],
                bm25_score=score,
                relevant=score > 0,
            )
        )

    return sorted(results, key=lambda item: (-item.score, item.index))
