"""Unit tests for HACO token budget selection."""

import pytest

from app.engine.token_budget import (
    select_contexts,
)

MODEL = "gpt-4o-mini"


def test_selection_stays_within_budget():
    contexts = [
        "Python async functions use await.",
        "Database indexing improves SQL performance.",
        "Python event loops schedule async tasks.",
    ]

    result = select_contexts(
        query="Python async functions",
        contexts=contexts,
        model=MODEL,
        token_budget=15,
    )

    assert result.used_tokens <= 15
    assert set(result.selected_indices).isdisjoint(result.excluded_indices)


def test_empty_query_does_not_select_arbitrarily():
    result = select_contexts(
        query="",
        contexts=["Python", "Java"],
        model=MODEL,
        token_budget=100,
    )

    assert result.selected_indices == []
    assert result.excluded_indices == [0, 1]


def test_invalid_budget_rejected():
    with pytest.raises(ValueError):
        select_contexts("Python", ["Python"], MODEL, 0)


def test_original_order_is_preserved():
    contexts = [
        "Python syntax overview.",
        "Python async functions.",
        "Python event loops.",
    ]

    result = select_contexts(
        query="Python",
        contexts=contexts,
        model=MODEL,
        token_budget=100,
    )

    assert result.selected_indices == sorted(result.selected_indices)


def test_all_contexts_are_accounted_for():
    contexts = [
        "Python functions.",
        "Unrelated astronomy.",
        "Python async tasks.",
    ]

    result = select_contexts(
        query="Python async",
        contexts=contexts,
        model=MODEL,
        token_budget=10,
    )

    all_indices = result.selected_indices + result.excluded_indices

    assert sorted(all_indices) == list(range(len(contexts)))
