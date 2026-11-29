"""Unit tests for BM25 relevance ranking."""

import pytest

from app.engine.bm25 import rank_documents


def test_relevant_context_ranks_first():
    contexts = [
        "Database indexing improves SQL performance.",
        "Python async functions use await.",
        "CSS controls website layouts.",
    ]

    ranked = rank_documents("Python async functions", contexts)

    assert ranked[0].index == 1
    assert ranked[0].score > ranked[1].score


def test_original_content_is_preserved():
    contexts = ["  Keep exact formatting!  ", "Another context."]

    ranked = rank_documents("formatting", contexts)

    assert ranked[0].text == contexts[0]


def test_empty_context_list():
    assert rank_documents("Python", []) == []


def test_empty_query_produces_zero_scores():
    ranked = rank_documents("", ["Python", "Java"])

    assert all(item.score == 0 for item in ranked)


def test_empty_documents_do_not_crash():
    ranked = rank_documents("Python", ["", ""])

    assert len(ranked) == 2
    assert all(item.score == 0 for item in ranked)


def test_ties_preserve_original_order():
    ranked = rank_documents("missing", ["A", "B", "C"])

    assert [item.index for item in ranked] == [0, 1, 2]


def test_invalid_parameters():
    with pytest.raises(ValueError):
        rank_documents("Python", ["Python"], b=1.5)

    with pytest.raises(ValueError):
        rank_documents("Python", ["Python"], k1=0)


def test_context_limit():
    with pytest.raises(ValueError):
        rank_documents("Python", ["example"] * 501)
