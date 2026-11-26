"""Test environment: isolated DB, deterministic (lexical) ranking, no Claude key.

Environment variables override `.env`, and must be set before `app` is imported.
"""

import os
import tempfile
from pathlib import Path

_db = Path(tempfile.mkdtemp(prefix="tokenwise-tests-")) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db.as_posix()}"
os.environ["SEMANTIC_RANKING"] = "false"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["RATE_LIMIT_REQUESTS"] = "1000"

import pytest

from app.engine import claude_tokens, semantic


@pytest.fixture(autouse=True)
def _reset_optional_services():
    """Each test starts without injected fakes."""
    yield
    claude_tokens.set_client(None)
    semantic.set_embedder(None)
