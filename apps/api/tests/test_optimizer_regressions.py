from app.engine.deduplication import remove_duplicate_lines
from app.engine.token_budget import select_contexts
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


def test_exact_duplicate_optional_context_does_not_consume_budget_twice():
    contexts = ["Python runs coroutines.", "Python runs coroutines.", "Python schedules tasks."]
    selected = select_contexts("Python", contexts, "gpt-4o-mini", 100, mandatory_indices=[1])
    assert selected.selected_indices == [1, 2]
    assert selected.excluded_indices == [0]


def test_relevant_context_that_cannot_fit_has_its_own_status():
    result = select_contexts("Python", ["Python supports coroutines."], "gpt-4o-mini", 1)
    assert result.status == "no_fit"
