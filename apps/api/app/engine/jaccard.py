"""Lexical similarity detection for the HACO optimization engine."""

from dataclasses import dataclass

from app.engine.text import tokenize


@dataclass(frozen=True)
class SimilarityMatch:
    """A pair of potentially redundant lines."""

    first_line: int
    second_line: int
    score: float


def tokenize_words(text: str) -> set[str]:
    """Normalize text into lowercase word sets."""
    return set(tokenize(text))


def jaccard_similarity(first: str, second: str) -> float:
    """Calculate intersection-over-union of word sets."""
    first_words = tokenize_words(first)
    second_words = tokenize_words(second)

    union = first_words | second_words

    if not union:
        return 1.0 if not first.strip() and not second.strip() else 0.0

    return len(first_words & second_words) / len(union)


def detect_similar_lines(
    text: str,
    threshold: float = 0.75,
    max_lines: int = 200,
) -> list[SimilarityMatch]:
    """Identify similar, non-identical lines for manual review."""

    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")

    if max_lines < 1:
        raise ValueError("max_lines must be positive")

    lines = [
        (number, line.strip())
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]

    # Bound quadratic pairwise comparison costs.
    lines = lines[:max_lines]

    matches: list[SimilarityMatch] = []

    for index, (first_number, first_text) in enumerate(lines):
        for second_number, second_text in lines[index + 1 :]:
            if first_text.casefold() == second_text.casefold():
                continue

            score = jaccard_similarity(first_text, second_text)

            if score >= threshold:
                matches.append(
                    SimilarityMatch(
                        first_line=first_number,
                        second_line=second_number,
                        score=round(score, 4),
                    )
                )

    return matches
