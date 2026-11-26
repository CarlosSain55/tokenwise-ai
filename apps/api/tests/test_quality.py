"""Unit tests for HACO quality diagnostics."""

import pytest

from app.engine.quality import evaluate_selection


def test_full_lexical_coverage():
    result = evaluate_selection(
        query="Python async functions",
        contexts=[
            "Python async functions use await.",
            "Database indexing improves SQL.",
        ],
        selected_indices=[0],
    )

    assert result.query_term_coverage == 100.0
    assert result.missing_query_terms == []
    assert result.relevant_excluded_indices == []
    assert result.review_required is False


def test_missing_query_terms():
    result = evaluate_selection(
        query="Python async functions",
        contexts=["Python functions explained."],
        selected_indices=[0],
    )

    assert "async" in result.missing_query_terms
    assert result.query_term_coverage < 100


def test_relevant_excluded_context():
    result = evaluate_selection(
        query="Python async",
        contexts=[
            "Python async functions use await.",
            "Python async tasks use event loops.",
        ],
        selected_indices=[0],
    )

    assert result.relevant_excluded_indices == [1]
    assert result.review_required is True


def test_unrelated_excluded_context():
    result = evaluate_selection(
        query="Python async",
        contexts=[
            "Python async functions use await.",
            "CSS controls website layout.",
        ],
        selected_indices=[0],
    )

    assert result.relevant_excluded_indices == []


def test_empty_selection_requires_review():
    result = evaluate_selection(
        query="Python",
        contexts=["Python functions."],
        selected_indices=[],
    )

    assert result.review_required is True
    assert result.query_term_coverage == 0


def test_invalid_selected_index():
    with pytest.raises(ValueError):
        evaluate_selection(
            query="Python",
            contexts=["Python functions."],
            selected_indices=[5],
        )


def test_duplicate_selected_index():
    with pytest.raises(ValueError):
        evaluate_selection(
            query="Python",
            contexts=["Python functions."],
            selected_indices=[0, 0],
        )
