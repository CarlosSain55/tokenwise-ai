"""Exact Claude token counts via Anthropic's ``messages.count_tokens`` endpoint.

Claude's tokenizer is not public, so counts come from the API. This is opt-in:
it runs only when an API key is configured and the user picks a Claude model,
and the text being measured is sent to Anthropic.
"""

from functools import lru_cache
from threading import Lock
from typing import Any


class TokenCountUnavailable(RuntimeError):
    """Raised when a remote token count cannot be obtained."""


_client: Any = None
_lock = Lock()


def configure(api_key: str | None) -> None:
    """Create the Anthropic client once at startup (no-op without a key)."""
    global _client
    with _lock:
        if not api_key:
            _client = None
            return
        try:
            import anthropic
        except ImportError:  # optional dependency
            _client = None
            return
        _client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=15.0)
    _cached_count.cache_clear()
    _overhead.cache_clear()


def set_client(client: Any) -> None:
    """Inject a client (tests)."""
    global _client
    _client = client
    _cached_count.cache_clear()
    _overhead.cache_clear()


def is_available() -> bool:
    return _client is not None


def _raw_count(text: str, model: str) -> int:
    if _client is None:
        raise TokenCountUnavailable("Claude token counts need ANTHROPIC_API_KEY on the API server.")
    try:
        response = _client.messages.count_tokens(
            model=model, messages=[{"role": "user", "content": text}]
        )
    except Exception as error:  # network, auth, rate limit: all surface the same way
        raise TokenCountUnavailable(f"Anthropic token counting failed: {error}") from error
    return int(response.input_tokens)


@lru_cache(maxsize=16)
def _overhead(model: str) -> int:
    # count_tokens measures a whole message; subtract the fixed message wrapper so
    # results describe the text itself. "a" is one token on every Claude tokenizer.
    return max(0, _raw_count("a", model) - 1)


@lru_cache(maxsize=4096)
def _cached_count(text: str, model: str) -> int:
    return max(0, _raw_count(text, model) - _overhead(model))


def count_claude_tokens(text: str, model: str) -> int:
    # The API rejects empty or whitespace-only content; those cost (almost) nothing.
    if not text.strip():
        return 0
    return _cached_count(text, model)
