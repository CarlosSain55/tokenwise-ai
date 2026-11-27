"""Quality diagnostics for HACO context selection.

Coverage is lexical (stemmed content words). When ranking used embeddings, blocks
judged relevant by meaning are also considered when flagging risky exclusions.
"""

from dataclasses import dataclass

from app.engine.bm25 import RankedContext, rank_contexts
from app.engine.text import (
    detect_corpus_language,
    ms_vocabulary,
    relevance_terms,
    surface_forms,
)


@dataclass(frozen=True)
class QualityEvaluation:
    """Transparent diagnostics for selected context."""

    query_term_coverage: float
    missing_query_terms: list[str]
    relevant_excluded_indices: list[int]
    review_required: bool
    warnings: list[str]


def evaluate_selection(
    query: str,
    contexts: list[str],
    selected_indices: list[int],
    *,
    ranked_contexts: list[RankedContext] | None = None,
) -> QualityEvaluation:
    """Check query-term coverage and excluded relevant context."""
    if len(set(selected_indices)) != len(selected_indices):
        raise ValueError("Duplicate selected context indices")
    if any(index < 0 or index >= len(contexts) for index in selected_indices):
        raise ValueError("Selected context index out of range")

    selected_set = set(selected_indices)
    language = detect_corpus_language(query, contexts)
    vocabulary = ms_vocabulary(query + " " + " ".join(contexts)) if language == "ms" else None
    forms = surface_forms(query, language, vocabulary)  # stem -> word as typed
    query_terms = set(forms)
    selected_text = "\n\n".join(contexts[index] for index in sorted(selected_set))
    selected_terms = set(relevance_terms(selected_text, language, vocabulary))

    covered = query_terms & selected_terms
    missing = sorted(forms[term] for term in query_terms - selected_terms)
    coverage = round(len(covered) / len(query_terms) * 100, 2) if query_terms else 0.0

    ranked = rank_contexts(query, contexts) if ranked_contexts is None else ranked_contexts
    relevant_excluded = sorted(
        item.index for item in ranked if item.index not in selected_set and item.relevant
    )

    warnings = ["Coverage counts shared words; it does not prove nothing important is missing."]
    if not selected_set:
        warnings.append("No context blocks were selected.")
    if missing:
        warnings.append("Some query terms are absent from selected context.")
    if relevant_excluded:
        warnings.append("Excluded blocks look relevant to the query; review them.")

    return QualityEvaluation(
        query_term_coverage=coverage,
        missing_query_terms=missing,
        relevant_excluded_indices=relevant_excluded,
        review_required=bool(missing) or bool(relevant_excluded) or not selected_set,
        warnings=warnings,
    )
