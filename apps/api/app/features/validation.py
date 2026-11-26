"""Validation shared by feature schemas."""

from app.engine import claude_tokens
from app.engine.models import get_model


def validate_model_id(value: str) -> str:
    """Accept only registered models whose token counter is usable on this server."""
    info = get_model(value)  # ValueError -> 422 for unknown models
    if info.provider == "anthropic" and not claude_tokens.is_available():
        raise ValueError(
            f"{info.label} needs ANTHROPIC_API_KEY on the API server for exact token counts."
        )
    return value
