"""Validation shared by feature schemas and routers."""

from fastapi import HTTPException

from app.core.config import settings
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


def model_requires_login(model_id: str) -> bool:
    return get_model(model_id).provider == "anthropic" and settings.claude_requires_login


def ensure_model_access(model_id: str, user) -> None:
    """Remote (paid) counters are for signed-in users only."""
    if user is None and model_requires_login(model_id):
        raise HTTPException(
            status_code=401,
            detail={
                "code": "LOGIN_REQUIRED",
                "message": "Sign in to use Claude models (they use the server's Anthropic quota).",
            },
        )
