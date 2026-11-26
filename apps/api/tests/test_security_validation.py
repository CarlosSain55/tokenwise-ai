"""Regression tests for optimization input validation."""

import pytest
from pydantic import ValidationError

from app.features.optimization.schemas import OptimizationRequest


def test_valid_prompt_is_accepted() -> None:
    request = OptimizationRequest(
        prompt="Explain Python authentication.",
        model="gpt-4o-mini",
    )

    assert request.prompt == "Explain Python authentication."


@pytest.mark.parametrize(
    "prompt",
    [
        "",
        "   ",
        "\n\t",
        "Hello\x00world",
        "A" * 100_001,
        "😀" * 70_000,
    ],
)
def test_invalid_prompts_are_rejected(prompt: str) -> None:
    with pytest.raises(ValidationError):
        OptimizationRequest(prompt=prompt)


def test_unsupported_model_is_rejected() -> None:
    with pytest.raises(ValidationError):
        OptimizationRequest(
            prompt="Explain Python.",
            model="unsupported-model",
        )


def test_non_string_prompt_is_rejected() -> None:
    with pytest.raises(ValidationError):
        OptimizationRequest(prompt=12345)
