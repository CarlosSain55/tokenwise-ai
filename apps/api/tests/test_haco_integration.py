"""Integration tests for HACO lexical similarity findings."""

from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt


def test_similarity_findings_are_returned():
    request = OptimizationRequest(
        prompt=(
            "Explain Python functions with clear examples.\n"
            "Explain Python functions with clear practical examples."
        )
    )

    result = analyze_prompt(request)

    assert len(result.similarity_matches) == 1
    assert result.similarity_matches[0].first_line == 1
    assert result.similarity_matches[0].second_line == 2


def test_similarity_does_not_delete_distinct_instructions():
    original = "Allow external libraries.\nDo not allow external libraries."

    result = analyze_prompt(OptimizationRequest(prompt=original))

    assert result.optimized_text == original
    assert result.removed_lines == 0
