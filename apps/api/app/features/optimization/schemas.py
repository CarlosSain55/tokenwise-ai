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
    warnings: list[str]
    similarity_matches: list[SimilarityFinding]
