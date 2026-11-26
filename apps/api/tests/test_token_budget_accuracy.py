"""Verify accurate token measurement for selected contexts."""

from app.engine.token_budget import (
    combine_contexts,
    select_contexts,
)
from app.engine.tokenizer import count_tokens

MODEL = "gpt-4o-mini"


def test_combined_output_matches_reported_tokens():
    contexts = [
        "Python async functions use await.",
        "Python event loops schedule coroutines.",
        "Database indexing improves performance.",
    ]

    result = select_contexts(
        query="Python async functions event loops",
        contexts=contexts,
        model=MODEL,
        token_budget=100,
    )

    output = combine_contexts(contexts, result.selected_indices)

    assert result.used_tokens == count_tokens(output, MODEL)
    assert result.used_tokens <= result.token_budget


def test_combined_output_preserves_original_order():
    contexts = [
        "Python syntax.",
        "Python async await.",
        "Python event loop.",
    ]

    result = select_contexts(
        query="Python async event loop",
        contexts=contexts,
        model=MODEL,
        token_budget=100,
    )

    output = combine_contexts(contexts, result.selected_indices)

    assert output == "\n\n".join(contexts[index] for index in result.selected_indices)


def test_tiny_budget_never_overflows():
    result = select_contexts(
        query="Python",
        contexts=["Python async functions and coroutines."],
        model=MODEL,
        token_budget=1,
    )

    assert result.used_tokens <= 1
