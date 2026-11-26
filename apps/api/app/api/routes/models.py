"""Supported models and server capabilities, consumed by the web app."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.engine import claude_tokens, semantic
from app.engine.compression import LEVELS
from app.engine.models import DEFAULT_MODEL, MODELS

router = APIRouter(tags=["meta"])


class ModelOut(BaseModel):
    id: str
    label: str
    provider: Literal["openai", "anthropic"]
    available: bool
    # Where counting happens: "local" (offline) or "remote" (text sent to the provider).
    counting: Literal["local", "remote"]
    note: str


class CapabilitiesOut(BaseModel):
    default_model: str
    models: list[ModelOut]
    compression_levels: list[str]
    semantic_ranking: bool


@router.get("/models", response_model=CapabilitiesOut)
def list_models() -> CapabilitiesOut:
    claude_ready = claude_tokens.is_available()
    models = []
    for model in MODELS:
        local = model.encoding is not None
        available = local or claude_ready
        note = model.note
        if not local:
            note = (
                "Exact count from Anthropic's API; your text is sent to Anthropic."
                if claude_ready
                else "Unavailable: set ANTHROPIC_API_KEY on the API server."
            )
        models.append(
            ModelOut(
                id=model.id,
                label=model.label,
                provider=model.provider,
                available=available,
                counting="local" if local else "remote",
                note=note,
            )
        )
    return CapabilitiesOut(
        default_model=DEFAULT_MODEL,
        models=models,
        compression_levels=list(LEVELS),
        semantic_ranking=semantic.is_available(),
    )
