"""Regression tests for HACO mandatory-context protection."""

import pytest

from app.engine.token_budget import (
    combine_contexts,
    select_contexts,
)
from app.engine.tokenizer import count_tokens

MODEL = "gpt-4o-mini"


def test_mandatory_instruction_is_retained():
    contexts = [
        "External libraries provide reusable packages.",
        "Do not use external libraries in this project.",
        "CSS defines visual layouts.",
    ]

    required_cost = count_tokens(contexts[1], MODEL)

    result = select_contexts(
        query="Explain library usage restrictions",
        contexts=contexts,
        model=MODEL,
        token_budget=required_cost,
        mandatory_indices=[1],
    )

    assert result.status == "selected"
    assert 1 in result.selected_indices
    assert result.missing_mandatory_indices == []
    assert result.used_tokens <= required_cost


def test_insufficient_budget_is_reported():
    contexts = ["Do not use external libraries in this project."]

    required = count_tokens(contexts[0], MODEL)

    result = select_contexts(
        query="Library restrictions",
        contexts=contexts,
        model=MODEL,
        token_budget=required - 1,
        mandatory_indices=[0],
    )

    assert result.status == "budget_insufficient"
    assert result.mandatory_tokens_required == required
    assert result.missing_mandatory_indices == [0]
    assert result.selected_indices == []


def test_multiple_mandatory_blocks_preserve_order():
    contexts = [
        "Python async functions use await.",
        "Do not use external libraries.",
        "Python event loops schedule tasks.",
    ]

    result = select_contexts(
        query="Python async",
        contexts=contexts,
        model=MODEL,
        token_budget=100,
        mandatory_indices=[2, 1],
    )

    assert result.status == "selected"
    assert {1, 2}.issubset(set(result.selected_indices))
    assert result.selected_indices == sorted(result.selected_indices)


def test_invalid_mandatory_index_is_rejected():
    with pytest.raises(ValueError):
        select_contexts(
            "Python",
            ["Python functions."],
            MODEL,
            100,
            mandatory_indices=[5],
        )


def test_duplicate_mandatory_indices_are_rejected():
    with pytest.raises(ValueError):
        select_contexts(
            "Python",
            ["Python functions."],
            MODEL,
            100,
            mandatory_indices=[0, 0],
        )


def test_mandatory_blocks_are_kept_without_lexical_match():
    contexts = [
        "Do not use external libraries.",
        "Python async functions use await.",
    ]

    result = select_contexts(
        query="Python async",
        contexts=contexts,
        model=MODEL,
        token_budget=100,
        mandatory_indices=[0],
    )

    assert 0 in result.selected_indices
    assert result.used_tokens == count_tokens(
        combine_contexts(contexts, result.selected_indices),
        MODEL,
    )
