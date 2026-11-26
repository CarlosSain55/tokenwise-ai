"""Registry of supported models: the single source of truth for API and web UI.

The web app reads this list from ``GET /api/v1/models``; add a model here only.
"""

from dataclasses import dataclass
from typing import Literal

Provider = Literal["openai", "anthropic"]


@dataclass(frozen=True)
class ModelInfo:
    id: str
    label: str
    provider: Provider
    # tiktoken encoding for local counting; None means counted by a remote API.
    encoding: str | None = None
    note: str = ""


MODELS: tuple[ModelInfo, ...] = (
    # OpenAI (also the models behind GitHub Copilot's GPT options). Counted locally.
    ModelInfo("gpt-4o-mini", "GPT-4o mini", "openai", "o200k_base"),
    ModelInfo("gpt-4o", "GPT-4o", "openai", "o200k_base"),
    ModelInfo("gpt-4.1", "GPT-4.1", "openai", "o200k_base"),
    ModelInfo("gpt-4.1-mini", "GPT-4.1 mini", "openai", "o200k_base"),
    ModelInfo("gpt-5", "GPT-5", "openai", "o200k_base"),
    ModelInfo("o3", "o3", "openai", "o200k_base"),
    ModelInfo("o4-mini", "o4-mini", "openai", "o200k_base"),
    ModelInfo("gpt-4", "GPT-4 (legacy)", "openai", "cl100k_base"),
    ModelInfo("gpt-3.5-turbo", "GPT-3.5 Turbo (legacy)", "openai", "cl100k_base"),
    # Anthropic. Exact counts via the count_tokens API (requires ANTHROPIC_API_KEY).
    ModelInfo("claude-opus-5-5", "Claude Opus 5.5", "anthropic"),
    ModelInfo("claude-sonnet-5-5", "Claude Sonnet 5.5", "anthropic"),
    ModelInfo("claude-haiku-5-5", "Claude Haiku 5.5", "anthropic"),
    ModelInfo("claude-fable-5-2", "Claude Fable 5.2", "anthropic"),
)

DEFAULT_MODEL = "gpt-4o-mini"

_BY_ID = {model.id: model for model in MODELS}


def get_model(model_id: str) -> ModelInfo:
    try:
        return _BY_ID[model_id]
    except KeyError:
        raise ValueError(f"Unsupported model: {model_id}") from None


def is_local(model_id: str) -> bool:
    """True when tokens are counted offline (exact and free to call repeatedly)."""
    return get_model(model_id).encoding is not None
