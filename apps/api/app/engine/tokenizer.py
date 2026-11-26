"""Exact token counting for every supported model.

OpenAI models are counted locally with tiktoken; Claude models via Anthropic's
count_tokens API (see ``claude_tokens``).
"""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import tiktoken

from app.engine.claude_tokens import count_claude_tokens
from app.engine.models import DEFAULT_MODEL, MODELS, get_model, is_local

__all__ = [
    "DEFAULT_MODEL",
    "SUPPORTED_MODELS",
    "count_many",
    "count_tokens",
    "is_local",
    "percentage",
]

SUPPORTED_MODELS: frozenset[str] = frozenset(model.id for model in MODELS)

_REMOTE_WORKERS = 8


@lru_cache(maxsize=4)
def _encoding(name: str) -> tiktoken.Encoding:
    # Encoders are expensive to build and reused heavily by budget selection.
    return tiktoken.get_encoding(name)


def count_tokens(text: str, model: str) -> int:
    """Count tokens for ``text`` with the tokenizer of ``model``."""
    info = get_model(model)  # raises ValueError for unknown models
    if info.encoding is not None:
        return len(_encoding(info.encoding).encode_ordinary(text))
    return count_claude_tokens(text, model)


def count_many(texts: list[str], model: str) -> list[int]:
    """Count several texts; remote counts run concurrently."""
    if is_local(model) or len(texts) < 2:
        return [count_tokens(text, model) for text in texts]
    with ThreadPoolExecutor(max_workers=_REMOTE_WORKERS) as pool:
        return list(pool.map(lambda text: count_tokens(text, model), texts))


def percentage(part: int, whole: int) -> float:
    """Return ``part / whole`` as a percentage rounded to 2 decimals (0 when whole is 0)."""
    return round(part / whole * 100, 2) if whole else 0.0
