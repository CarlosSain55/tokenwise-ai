"""Token-budget selection with mandatory-context protection."""

from dataclasses import dataclass, field
from typing import Literal

from app.engine.bm25 import RankedContext
from app.engine.ranking import RankingMethod, RankingMode, rank
from app.engine.tokenizer import count_many, count_tokens, is_local

CONTEXT_SEPARATOR = "\n\n"

SelectionStatus = Literal["selected", "budget_insufficient", "no_relevance", "no_fit"]


@dataclass(frozen=True)
class ContextSelection:
    """Traceable selection result with mandatory-context diagnostics."""

    selected_indices: list[int]
    excluded_indices: list[int]
    used_tokens: int
    token_budget: int
    status: SelectionStatus = "selected"
    mandatory_tokens_required: int = 0
    missing_mandatory_indices: list[int] = field(default_factory=list)
    ranked_contexts: list[RankedContext] = field(default_factory=list)
    ranking_method: RankingMethod = "lexical"


def combine_contexts(contexts: list[str], selected_indices: list[int]) -> str:
    """Combine selected blocks in their original order."""
    return CONTEXT_SEPARATOR.join(contexts[index] for index in sorted(selected_indices))


def _validate_mandatory(mandatory_indices: list[int] | None, size: int) -> list[int]:
    mandatory = list(mandatory_indices) if mandatory_indices is not None else []
    if len(mandatory) != len(set(mandatory)):
        raise ValueError("Duplicate mandatory context indices")
    if any(
        not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < size
        for index in mandatory
    ):
        raise ValueError("Mandatory context index out of range")
    return sorted(mandatory)


def _candidates(ranked: list[RankedContext], mandatory: set[int], contexts: list[str]):
    """Relevant optional blocks in rank order, skipping exact duplicates of kept text."""
    seen = {contexts[index] for index in mandatory}
    for item in ranked:
        if item.index in mandatory or not item.relevant or item.text in seen:
            continue
        seen.add(item.text)
        yield item


def _greedy_exact(contexts, model, budget, selected, used, candidates):
    """Local tokenizers: re-count the exact combined text for every candidate."""
    for item in candidates:
        candidate = sorted([*selected, item.index])
        tokens = count_tokens(combine_contexts(contexts, candidate), model)
        if tokens <= budget:
            selected, used = candidate, tokens
    return selected, used


def _greedy_remote(contexts, model, budget, selected, used, candidates, mandatory_count):
    """Remote tokenizers: plan with per-block counts, then verify exactly.

    Re-counting every candidate would cost one API call each, so plan using the
    sum of block counts (plus a 1-token separator), then confirm with a single
    exact count and drop the lowest-ranked optional blocks until it fits.
    """
    candidates = list(candidates)
    costs = count_many([item.text for item in candidates], model)
    added: list[int] = []
    estimate = used
    for item, cost in zip(candidates, costs):
        step = cost + (1 if selected or added else 0)
        if estimate + step <= budget:
            added.append(item.index)
            estimate += step

    chosen = sorted([*selected, *added])
    exact = count_tokens(combine_contexts(contexts, chosen), model) if chosen else 0
    while exact > budget and len(chosen) > mandatory_count and added:
        chosen.remove(added.pop())  # lowest-ranked optional block
        exact = count_tokens(combine_contexts(contexts, chosen), model) if chosen else 0
    return chosen, exact


def select_contexts(
    query: str,
    contexts: list[str],
    model: str,
    token_budget: int,
    mandatory_indices: list[int] | None = None,
    *,
    ranking_mode: RankingMode = "lexical",
    relevance_threshold: float = 0.62,
) -> ContextSelection:
    """Prioritize mandatory context, then add ranked relevant blocks that fit.

    The token budget covers combined context text, not the full prompt.
    If mandatory context exceeds the budget, fail closed rather than
    returning an incomplete optimized context as a valid selection.
    """
    if token_budget <= 0:
        raise ValueError("token_budget must be positive")

    mandatory = _validate_mandatory(mandatory_indices, len(contexts))
    mandatory_set = set(mandatory)
    mandatory_tokens = (
        count_tokens(combine_contexts(contexts, mandatory), model) if mandatory else 0
    )

    if mandatory_tokens > token_budget:
        return ContextSelection(
            selected_indices=[],
            excluded_indices=list(range(len(contexts))),
            used_tokens=0,
            token_budget=token_budget,
            status="budget_insufficient",
            mandatory_tokens_required=mandatory_tokens,
            missing_mandatory_indices=mandatory,
        )

    # Rank only once the request is known to be satisfiable.
    # rank_contexts also enforces the block limit and BM25 parameters.
    ranked, method = rank(
        query, contexts, mode=ranking_mode, relevance_threshold=relevance_threshold
    )
    candidates = list(_candidates(ranked, mandatory_set, contexts))

    if is_local(model):
        selected, used = _greedy_exact(
            contexts, model, token_budget, mandatory.copy(), mandatory_tokens, candidates
        )
    else:
        selected, used = _greedy_remote(
            contexts,
            model,
            token_budget,
            mandatory.copy(),
            mandatory_tokens,
            candidates,
            len(mandatory),
        )

    selected_set = set(selected)
    status: SelectionStatus = "no_fit" if candidates else "no_relevance"
    if selected:
        status = "selected"

    return ContextSelection(
        selected_indices=selected,
        excluded_indices=[index for index in range(len(contexts)) if index not in selected_set],
        used_tokens=used,
        token_budget=token_budget,
        status=status,
        ranked_contexts=ranked,
        mandatory_tokens_required=mandatory_tokens,
        ranking_method=method,
    )
