"""Context selection use case: rank, budget, compose and evaluate."""

from app.core.config import settings
from app.engine.composer import compose_prompt
from app.engine.quality import evaluate_selection
from app.engine.token_budget import ContextSelection, combine_contexts, select_contexts
from app.engine.tokenizer import count_tokens, percentage
from app.features.context.schemas import (
    ContextItem,
    ContextSelectionRequest,
    ContextSelectionResponse,
)

SELECTION_WARNINGS = [
    "Relevance is estimated (shared words, plus meaning when hybrid ranking is on).",
    "Excluded context may contain important information. Review before use.",
    "Token budget applies to selected context only, not the full LLM request.",
]


class MandatoryBudgetInsufficient(Exception):
    """Mandatory blocks alone exceed the requested token budget."""

    def __init__(self, selection: ContextSelection):
        super().__init__("Increase the token budget to retain mandatory context.")
        self.selection = selection

    def to_detail(self) -> dict:
        return {
            "code": "MANDATORY_BUDGET_INSUFFICIENT",
            "message": str(self),
            "token_budget": self.selection.token_budget,
            "mandatory_tokens_required": self.selection.mandatory_tokens_required,
            "mandatory_indices": self.selection.missing_mandatory_indices,
        }


def select_context(request: ContextSelectionRequest) -> ContextSelectionResponse:
    """Rank and select context without server-side persistence.

    Raises:
        MandatoryBudgetInsufficient: when mandatory blocks cannot fit the budget.
    """
    contexts, model = request.contexts, request.model

    selection = select_contexts(
        query=request.query,
        contexts=contexts,
        model=model,
        token_budget=request.token_budget,
        mandatory_indices=request.mandatory_indices,
        ranking_mode=request.ranking,
        relevance_threshold=settings.semantic_relevance_threshold,
    )
    # Fail fast before doing any further measurement work.
    if selection.status == "budget_insufficient":
        raise MandatoryBudgetInsufficient(selection)

    # Context-only comparison, using identical separators on both sides.
    original_tokens = count_tokens(combine_contexts(contexts, list(range(len(contexts)))), model)
    optimized_tokens = selection.used_tokens
    saved_tokens = original_tokens - optimized_tokens

    # Complete prompt comparison, using identical formatting on both sides.
    optimized_prompt = compose_prompt(
        request.query, [contexts[index] for index in selection.selected_indices]
    )
    original_prompt_tokens = count_tokens(compose_prompt(request.query, contexts), model)
    optimized_prompt_tokens = count_tokens(optimized_prompt, model)
    prompt_tokens_saved = original_prompt_tokens - optimized_prompt_tokens

    quality = evaluate_selection(
        query=request.query,
        contexts=contexts,
        selected_indices=selection.selected_indices,
        ranked_contexts=selection.ranked_contexts,
    )

    selected = set(selection.selected_indices)
    selected_contexts: list[ContextItem] = []
    excluded_contexts: list[ContextItem] = []
    for item in selection.ranked_contexts:
        record = ContextItem(
            index=item.index,
            text=item.text,
            bm25_score=item.bm25_score,
            semantic_score=item.semantic_score,
            score=item.score,
        )
        (selected_contexts if item.index in selected else excluded_contexts).append(record)

    return ContextSelectionResponse(
        selection_status=selection.status,
        ranking_method=selection.ranking_method,
        model=model,
        query=request.query,
        token_budget=request.token_budget,
        original_context_tokens=original_tokens,
        optimized_context_tokens=optimized_tokens,
        saved_tokens=saved_tokens,
        reduction_percentage=percentage(saved_tokens, original_tokens),
        used_tokens=selection.used_tokens,
        selected_text=combine_contexts(contexts, selection.selected_indices),
        optimized_prompt=optimized_prompt,
        original_prompt_tokens=original_prompt_tokens,
        optimized_prompt_tokens=optimized_prompt_tokens,
        prompt_tokens_saved=prompt_tokens_saved,
        prompt_reduction_percentage=percentage(prompt_tokens_saved, original_prompt_tokens),
        selected_contexts=selected_contexts,
        excluded_contexts=excluded_contexts,
        warnings=list(SELECTION_WARNINGS),
        query_term_coverage=quality.query_term_coverage,
        missing_query_terms=quality.missing_query_terms,
        relevant_excluded_indices=quality.relevant_excluded_indices,
        review_required=quality.review_required,
        quality_warnings=quality.warnings,
    )
