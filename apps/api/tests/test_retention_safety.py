"""Regression checks documenting known HACO selection limitations."""

from app.engine.token_budget import (
    select_contexts,
)
from app.engine.tokenizer import count_tokens

MODEL = "gpt-4o-mini"


def test_stemming_keeps_required_negative_instruction():
    """Previously a known gap: 'library usage' did not match 'use ... libraries'."""
    contexts = [
        "External libraries provide reusable packages.",
        "Do not use external libraries in this project.",
        "CSS defines visual layouts.",
    ]

    result = select_contexts(
        query="Explain library usage restrictions",
        contexts=contexts,
        model=MODEL,
        token_budget=15,
    )

    assert 1 in result.selected_indices


def test_selection_misses_required_block_when_no_words_overlap():
    """Lexical ranking still cannot connect synonyms with no shared words."""
    contexts = [
        "External libraries provide reusable packages.",
        "Third-party dependencies are forbidden here.",
        "CSS defines visual layouts.",
    ]

    result = select_contexts(
        query="Explain library rules",
        contexts=contexts,
        model=MODEL,
        token_budget=15,
    )

    required = {1}
    assert required - set(result.selected_indices)


def test_mandatory_context_has_measurable_token_cost():
    mandatory = "Do not use external libraries in this project."

    cost = count_tokens(mandatory, MODEL)

    assert cost > 0

    # Future mandatory selection must check whether the complete
    # composed output fits, including separators and other context.


def test_selected_and_excluded_contexts_remain_traceable():
    contexts = [
        "Python functions use async and await.",
        "Database indexes improve SQL queries.",
        "Python event loops schedule coroutines.",
    ]

    result = select_contexts(
        query="Python async event loops",
        contexts=contexts,
        model=MODEL,
        token_budget=30,
    )

    assert sorted(result.selected_indices + result.excluded_indices) == list(range(len(contexts)))
