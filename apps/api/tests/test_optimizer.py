"""Unit tests focus on preservation and token-count correctness."""

from app.engine.deduplication import remove_duplicate_lines
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt


def test_adjacent_duplicate_line_removed() -> None:
    text = "Explain Python.\nExplain Python.\nUse Python 3.12."
    optimized, removed, _ = remove_duplicate_lines(text)
    assert optimized == "Explain Python.\nUse Python 3.12."
    assert removed == 1


def test_structured_input_untouched() -> None:
    code = "```python\nprint(1)\nprint(1)\n```"
    assert remove_duplicate_lines(code)[0] == code


def test_nonadjacent_repetition_retained() -> None:
    text = "A\nB\nA"
    assert remove_duplicate_lines(text)[0] == text


def test_token_measurement_is_consistent() -> None:
    request = OptimizationRequest(
        prompt="Explain Python.\nExplain Python.\nUse Python 3.12.",
        model="gpt-4o-mini",
    )
    result = analyze_prompt(request)
    assert result.original_tokens >= result.optimized_tokens
    assert result.saved_tokens == result.original_tokens - result.optimized_tokens
    assert "Python 3.12" in result.optimized_text
