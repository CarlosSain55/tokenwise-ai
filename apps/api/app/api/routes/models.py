"""Supported models and server capabilities, consumed by the web app."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.auth import auth_enabled
from app.engine import claude_tokens, semantic
from app.engine.compression import LEVELS
from app.engine.models import DEFAULT_MODEL, MODELS, PRICES_AS_OF
from app.features.validation import model_requires_login

router = APIRouter(tags=["meta"])


class ModelOut(BaseModel):
    id: str
    label: str
    provider: Literal["openai", "anthropic"]
    available: bool
    # Where counting happens: "local" (offline) or "remote" (text sent to the provider).
    counting: Literal["local", "remote"]
    requires_login: bool
    # USD per 1M input tokens (list price, see prices_as_of); None if unknown.
    input_price_per_million: float | None
    note: str


class CapabilitiesOut(BaseModel):
    default_model: str
    models: list[ModelOut]
    compression_levels: list[str]
    semantic_ranking: bool
    auth_enabled: bool
    prices_as_of: str


@router.get("/models", response_model=CapabilitiesOut)
def list_models() -> CapabilitiesOut:
    claude_ready = claude_tokens.is_available()
    models = []
    for model in MODELS:
        local = model.encoding is not None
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
                available=local or claude_ready,
                counting="local" if local else "remote",
                requires_login=model_requires_login(model.id),
                input_price_per_million=model.input_price_per_million,
                note=note,
            )
        )
    return CapabilitiesOut(
        default_model=DEFAULT_MODEL,
        models=models,
        compression_levels=list(LEVELS),
        semantic_ranking=semantic.is_enabled(),
        auth_enabled=auth_enabled(),
        prices_as_of=PRICES_AS_OF,
    )
