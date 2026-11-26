"""Unit tests for HACO lexical similarity detection."""

import pytest

from app.engine.jaccard import (
    detect_similar_lines,
    jaccard_similarity,
)


def test_identical_sentences_have_full_similarity():
    score = jaccard_similarity(
        "Explain Python functions.",
        "Explain Python functions.",
    )
    assert score == 1.0


def test_unrelated_sentences_have_zero_similarity():
    score = jaccard_similarity(
        "Python functions",
        "Database indexing",
    )
    assert score == 0.0


def test_similarity_is_case_insensitive():
    score = jaccard_similarity(
        "HELLO Python",
        "hello python",
    )
    assert score == 1.0


def test_detect_similar_lines():
    text = (
        "Explain Python functions with clear examples.\n"
        "Explain Python functions with practical examples.\n"
        "Describe database indexing."
    )

    matches = detect_similar_lines(text, threshold=0.7)

    assert len(matches) == 1
    assert matches[0].first_line == 1
    assert matches[0].second_line == 2
    assert matches[0].score >= 0.7


def test_different_meaning_must_not_be_auto_removed():
    text = "Allow external libraries.\nDo not allow external libraries."

    # The two sentences share 3 of 5 unique words.
    assert jaccard_similarity(
        "Allow external libraries.",
        "Do not allow external libraries.",
    ) == pytest.approx(0.60)

    matches = detect_similar_lines(text, threshold=0.60)

    # A match is advisory, never permission to remove a line.
    assert len(matches) == 1
    assert matches[0].score == pytest.approx(0.60)


def test_invalid_threshold_is_rejected():
    with pytest.raises(ValueError):
        detect_similar_lines("A\nB", threshold=1.5)
