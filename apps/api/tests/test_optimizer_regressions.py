from app.engine.deduplication import remove_duplicate_lines
from app.engine.tokenizer import count_tokens
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt


def test_pasted_token_marker_is_counted_as_text():
    prompt = "Explain the literal marker <|endoftext|>."
    result = analyze_prompt(OptimizationRequest(prompt=prompt))
    assert result.original_tokens == count_tokens(prompt, "gpt-4o-mini")
    assert result.optimized_text == prompt


def test_indented_prose_and_tilde_fenced_code_are_preserved():
    for prompt in ("  repeat\nrepeat\n", "~~~python\nprint(1)\nprint(1)\n~~~"):
        assert remove_duplicate_lines(prompt)[:2] == (prompt, 0)
