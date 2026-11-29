"""Request and response contracts for the optimization API."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.engine.compression import Level
from app.engine.models import DEFAULT_MODEL
from app.features.validation import validate_model_id

MAX_PROMPT_CHARS = 100_000
MAX_PROMPT_BYTES = 256_000


class OptimizationRequest(BaseModel):
    """Validate user input before running optimization."""

    prompt: str = Field(
        ...,
        min_length=1,
        max_length=MAX_PROMPT_CHARS,
        strict=True,
        description="Text to analyze and optimize.",
    )
    model: str = Field(default=DEFAULT_MODEL, description="Model id from GET /models.")
    level: Level = Field(
        default="balanced",
        description="safe: whitespace + adjacent duplicates. balanced: + repeats and "
        "filler/wordy phrases. aggressive: + near-duplicate lines and markdown emphasis.",
    )
    concise_answer: bool = Field(
        default=False,
        description="Append a short instruction asking for a concise answer. Answers usually "
        "cost far more tokens than prompts. Skipped if the prompt already sets a length/format.",
    )

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        """Reject invalid text while preserving the original content."""
        if not value.strip():
            raise ValueError("Prompt cannot contain only whitespace.")
        if "\x00" in value:
            raise ValueError("Prompt contains a null character.")
        # Character limits alone do not bound UTF-8 payload size.
        if len(value.encode("utf-8")) > MAX_PROMPT_BYTES:
            raise ValueError("Prompt exceeds the allowed byte limit.")
        return value

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        return validate_model_id(value)


class SimilarityFinding(BaseModel):
    """A pair of potentially redundant lines (1-based line numbers). Advisory only."""

    first_line: int
    second_line: int
    score: float
    method: Literal["lexical", "semantic"] = "lexical"
    # One line negates and the other does not: they may mean opposite things.
    opposite_meaning_risk: bool = False


class SentenceRelevance(BaseModel):
    """BM25 (+ embedding) relevance of one sentence to the prompt's instruction."""

    line: int  # 1-based line in the optimized text
    text: str
    # instruction / constraint are protected; low_relevance is a review hint only.
    role: Literal["instruction", "constraint", "related", "low_relevance"]
    reason: Literal[
        "instruction", "constraint", "shared_words", "similar_meaning", "continues_topic", "none"
    ]
    bm25_score: float
    semantic_score: float | None = None


class RelevanceAnalysis(BaseModel):
    """Which sentences serve the main instruction. Nothing is removed automatically."""

    instruction: str
    method: Literal["lexical", "hybrid"]
    sentences: list[SentenceRelevance]
    low_relevance_count: int


class AppliedChange(BaseModel):
    rule: str
    description: str
    count: int


class OptimizationResponse(BaseModel):
    """Structured response returned by the optimization engine."""

    original_text: str
    optimized_text: str
    original_tokens: int
    optimized_tokens: int
    saved_tokens: int
    reduction_percentage: float
    removed_lines: int
    model: str
    level: Level
    strategy: str
    changes: list[AppliedChange]
    # Concise-answer instruction (opt-in): whether it was added and what it cost.
    concise_instruction_added: bool = False
    concise_instruction_tokens: int = 0
    warnings: list[str]
    similarity_matches: list[SimilarityFinding]
    # None when the prompt has fewer than two sentences to compare.
    relevance: RelevanceAnalysis | None = None
