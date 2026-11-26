"""Plain token counting (used to re-measure a prompt after the user undoes edits)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.core.auth import get_optional_user
from app.engine.models import DEFAULT_MODEL
from app.engine.tokenizer import count_tokens
from app.features.optimization.schemas import MAX_PROMPT_BYTES, MAX_PROMPT_CHARS
from app.features.validation import ensure_model_access, validate_model_id

router = APIRouter(prefix="/tokens", tags=["tokens"])


class CountIn(BaseModel):
    text: str = Field(max_length=MAX_PROMPT_CHARS, strict=True)
    model: str = DEFAULT_MODEL

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Text contains a null character.")
        if len(value.encode("utf-8")) > MAX_PROMPT_BYTES:
            raise ValueError("Text exceeds the allowed byte limit.")
        return value

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        return validate_model_id(value)


class CountOut(BaseModel):
    model: str
    tokens: int


@router.post("/count", response_model=CountOut)
def count(body: CountIn, user: Annotated[object, Depends(get_optional_user)]) -> CountOut:
    ensure_model_access(body.model, user)
    return CountOut(model=body.model, tokens=count_tokens(body.text, body.model))
