"""Validated contracts for context relevance and budget selection."""

from pydantic import BaseModel, Field, StrictInt, field_validator, model_validator

from app.engine.models import DEFAULT_MODEL
from app.engine.ranking import RankingMethod, RankingMode
from app.engine.token_budget import SelectionStatus
from app.features.validation import validate_model_id

MAX_QUERY_CHARS = 10_000
MAX_CONTEXT_BLOCKS = 500
MAX_TOTAL_CONTEXT_CHARS = 100_000
MAX_TOKEN_BUDGET = 8192


class ContextSelectionRequest(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY_CHARS)
    contexts: list[str] = Field(min_length=1, max_length=MAX_CONTEXT_BLOCKS)
    model: str = DEFAULT_MODEL
    token_budget: int = Field(ge=1, le=MAX_TOKEN_BUDGET)
    mandatory_indices: list[StrictInt] = Field(default_factory=list, max_length=MAX_CONTEXT_BLOCKS)
    # auto: meaning-based hybrid when the server supports it, otherwise BM25 only.
    ranking: RankingMode = "auto"

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        return validate_model_id(value)

    @model_validator(mode="after")
    def validate_content(self):
        if not self.query.strip():
            raise ValueError("Query must not be blank")
        if any(not context.strip() for context in self.contexts):
            raise ValueError("Context blocks must not be blank")
        if sum(len(text) for text in self.contexts) > MAX_TOTAL_CONTEXT_CHARS:
            raise ValueError("Total context length exceeds limit")
        if len(self.mandatory_indices) != len(set(self.mandatory_indices)):
            raise ValueError("Duplicate mandatory context indices")
        if any(index < 0 or index >= len(self.contexts) for index in self.mandatory_indices):
            raise ValueError("Mandatory context index out of range")
        return self


class ContextItem(BaseModel):
    index: int
    text: str
    bm25_score: float
    # Cosine similarity to the query (hybrid ranking only).
    semantic_score: float | None = None
    # Combined ranking score used for ordering.
    score: float = 0.0


class ContextSelectionResponse(BaseModel):
    selection_status: SelectionStatus
    ranking_method: RankingMethod
    model: str
    query: str
    token_budget: int

    # Context-only measurements (the budget applies here).
    original_context_tokens: int
    optimized_context_tokens: int
    saved_tokens: int
    reduction_percentage: float
    used_tokens: int
    selected_text: str

    # Full composed prompt measurements (query + context).
    optimized_prompt: str
    original_prompt_tokens: int
    optimized_prompt_tokens: int
    prompt_tokens_saved: int
    prompt_reduction_percentage: float

    selected_contexts: list[ContextItem]
    excluded_contexts: list[ContextItem]
    warnings: list[str]

    # Lexical quality diagnostics.
    query_term_coverage: float
    missing_query_terms: list[str]
    relevant_excluded_indices: list[int]
    review_required: bool
    quality_warnings: list[str]
