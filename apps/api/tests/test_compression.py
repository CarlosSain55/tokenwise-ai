"""Compression pipeline: real savings, with code and meaning protected."""

import pytest

from app.engine.compression import compress
from app.engine.tokenizer import count_tokens
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt

CHATTY = """Hello! Could you please help me write a Python function that sorts a list?
I would like you to make sure that the function is efficient.   Please use type hints.


In order to test it, please write a few unit tests as well as a short explanation.
Please use type hints.
Thank you so much in advance!"""


def test_balanced_removes_filler_wordiness_and_repeats():
    result = compress(CHATTY, "balanced")
    text = result.text
    assert "please" not in text.lower()
    assert "Thank you" not in text
    assert "In order to" not in text and "To test it" in text
    assert text.count("type hints") == 1
    # Every real instruction survives.
    for needed in ("Python function", "sorts a list", "efficient", "type hints", "unit tests"):
        assert needed in text
    assert count_tokens(text, "gpt-4o-mini") < count_tokens(CHATTY, "gpt-4o-mini") * 0.7


def test_fenced_code_is_never_modified():
    code = "```python\ndef f(x):    return x  # please  keep\ndef f(x):    return x  # please  keep\n```"
    for level in ("safe", "balanced", "aggressive"):
        assert compress(code, level).text == code


def test_inline_code_is_preserved():
    text = "Please run `please  --in order to` now."
    assert "`please  --in order to`" in compress(text, "balanced").text


def test_space_after_inline_code_survives_filler_removal():
    text = "Explain `let` and `var` in JavaScript. Please do not mention TypeScript."
    result = compress(text, "balanced").text
    assert "`var` in JavaScript" in result
    assert result.endswith("Do not mention TypeScript.")


def test_no_trailing_space_after_removed_closing_thanks():
    result = compress("Keep it under 80 words. Thank you!", "balanced").text
    assert result == "Keep it under 80 words."


def test_untouched_lines_are_byte_identical():
    text = "lowercase start stays lowercase.\nAnother  line   with spaces kept? no."
    # Only whitespace may change; wording and capitalization never do.
    assert compress(text, "balanced").text == (
        "lowercase start stays lowercase.\nAnother line with spaces kept? no."
    )


def test_opposite_instructions_are_both_kept():
    text = "Allow external libraries.\nDo not allow external libraries."
    for level in ("safe", "balanced", "aggressive"):
        assert compress(text, level).text == text


def test_mid_sentence_question_is_not_mangled():
    text = "What would you recommend for caching?"
    assert compress(text, "balanced").text == text


def test_short_structural_repeats_are_kept():
    text = "Example:\nfoo\nExample:\nbar"
    assert compress(text, "balanced").text == text


def test_safe_level_only_touches_whitespace_and_adjacent_duplicates():
    text = "Please explain this.\nPlease explain this.\nIn order to  learn."
    result = compress(text, "safe").text
    assert result == "Please explain this.\nIn order to learn."


def test_aggressive_removes_contained_near_duplicates_and_emphasis():
    text = "Write **clear** Python examples with comments.\nWrite clear Python examples."
    result = compress(text, "aggressive").text
    assert result == "Write clear Python examples with comments."


@pytest.mark.parametrize("level", ["safe", "balanced", "aggressive"])
def test_service_never_increases_tokens(level):
    for prompt in (CHATTY, "x", "Explain the literal marker <|endoftext|>."):
        result = analyze_prompt(OptimizationRequest(prompt=prompt, level=level))
        assert result.optimized_tokens <= result.original_tokens
        assert result.saved_tokens == result.original_tokens - result.optimized_tokens


def test_service_reports_applied_changes():
    result = analyze_prompt(OptimizationRequest(prompt=CHATTY))
    rules = {change.rule for change in result.changes}
    assert {"filler_phrases", "wordy_phrases", "whitespace"} <= rules
    assert result.level == "balanced"
    assert result.reduction_percentage > 25


def test_nothing_to_do_explains_why():
    result = analyze_prompt(OptimizationRequest(prompt="Summarize the attached report."))
    assert result.optimized_text == "Summarize the attached report."
    assert result.changes == []
    assert any("aggressive" in warning for warning in result.warnings)


# ---------------------------------------------------------------- concise answers


def test_concise_instruction_is_opt_in():
    result = analyze_prompt(OptimizationRequest(prompt=CHATTY))
    assert result.concise_instruction_added is False


def test_concise_instruction_added_and_reported():
    from app.engine.brevity import CONCISE_INSTRUCTION

    result = analyze_prompt(OptimizationRequest(prompt=CHATTY, concise_answer=True))
    assert result.concise_instruction_added is True
    assert result.optimized_text.endswith(CONCISE_INSTRUCTION)
    assert result.concise_instruction_tokens > 0
    assert any(change.rule == "concise_instruction" for change in result.changes)
    assert result.optimized_tokens == count_tokens(result.optimized_text, "gpt-4o-mini")
    assert result.strategy.endswith("_concise")


@pytest.mark.parametrize(
    "prompt",
    [
        "Answer with only 'yes' or 'no': Is 97 prime?",
        "Summarize this in three bullet points: ...",
        "Write a story in under 200 words.",
        "Explain TCP in detail.",
        "Be brief: what is DNS?",
    ],
)
def test_concise_instruction_respects_existing_length_rules(prompt):
    result = analyze_prompt(OptimizationRequest(prompt=prompt, concise_answer=True))
    assert result.concise_instruction_added is False
    assert any("already sets a length" in warning for warning in result.warnings)


def test_concise_instruction_never_lands_inside_code():
    prompt = "Explain this:\n```python\nprint(1)\n```"
    result = analyze_prompt(OptimizationRequest(prompt=prompt, concise_answer=True))
    assert result.optimized_text.startswith(prompt.rstrip())
    assert "```\n\n" in result.optimized_text
