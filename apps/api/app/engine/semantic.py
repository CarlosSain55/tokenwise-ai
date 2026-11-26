"""Optional meaning-based similarity using local sentence embeddings.

Install with ``pip install ".[semantic]"`` (fastembed + ONNX, runs offline after the
first model download). When unavailable or disabled, callers fall back to lexical
methods. Embeddings judge topic, not polarity: "Allow X" and "Do not allow X" score
as near-identical, so results are advisory and paired with a negation check.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from threading import Lock
from typing import Protocol

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    def similarities(self, query: str, documents: list[str]) -> list[float]: ...

    def pairwise(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedder:
    """Cosine similarity with a small local embedding model."""

    def __init__(self, model_name: str):
        from fastembed import TextEmbedding  # optional dependency

        self._model = TextEmbedding(model_name)

    def _vectors(self, texts: list[str]):
        import numpy as np

        vectors = np.array(list(self._model.embed(texts)))
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def similarities(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        vectors = self._vectors([query, *documents])
        return [float(score) for score in vectors[1:] @ vectors[0]]

    def pairwise(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._vectors(texts)
        return (vectors @ vectors.T).tolist()


_enabled = False
_model_name = ""
_override: Embedder | None = None
_lock = Lock()


def configure(enabled: bool, model_name: str) -> None:
    global _enabled, _model_name
    _enabled, _model_name = enabled, model_name
    _load.cache_clear()


def set_embedder(embedder: Embedder | None) -> None:
    """Inject an embedder (tests); ``None`` restores normal loading."""
    global _override
    _override = embedder


@lru_cache(maxsize=1)
def _load(model_name: str) -> Embedder | None:
    try:
        return FastEmbedder(model_name)
    except Exception as error:  # noqa: BLE001 - any failure (import, download) -> lexical
        logger.info("Semantic ranking unavailable (%s); using lexical ranking.", error)
        return None


def get_embedder() -> Embedder | None:
    """The active embedder, or None when semantic features are off/unavailable."""
    if _override is not None:
        return _override
    if not _enabled:
        return None
    with _lock:
        return _load(_model_name)


def is_available() -> bool:
    return get_embedder() is not None


def is_enabled() -> bool:
    """Cheap check (no model load): semantics on and the package installed."""
    if _override is not None:
        return True
    if not _enabled:
        return False
    import importlib.util

    return importlib.util.find_spec("fastembed") is not None


def warm_up() -> None:
    """Load the model ahead of the first request (call from a background thread)."""
    if is_enabled():
        get_embedder()
