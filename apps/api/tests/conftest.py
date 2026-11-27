"""Test environment: isolated DB, deterministic (lexical) ranking, no Claude key.

Environment variables override `.env`, and must be set before `app` is imported.
"""

import os
import tempfile
from pathlib import Path

_db = Path(tempfile.mkdtemp(prefix="tokenwise-tests-")) / "test.db"
# TEST_DATABASE_URL runs the suite against another database, e.g. PostgreSQL
# (see scripts/test_postgres.py). Default: a throwaway SQLite file.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_db.as_posix()}"
os.environ["ENVIRONMENT"] = "development"
os.environ["SEMANTIC_RANKING"] = "false"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["RATE_LIMIT_REQUESTS"] = "1000"
os.environ["RATE_LIMIT_USER_REQUESTS"] = "1000"
os.environ["ADMIN_EMAILS"] = "admin@example.com, Boss@Example.com"
os.environ["API_TOKEN_SECRET"] = "test-secret-that-is-long-enough-for-hs256-0123456789"

import pytest

from app.db.migrate import upgrade_to_head
from app.engine import claude_tokens, semantic

# Create the schema once, exactly as production does (Alembic, not create_all).
upgrade_to_head()


@pytest.fixture(autouse=True)
def _reset_optional_services():
    """Each test starts without injected fakes."""
    yield
    claude_tokens.set_client(None)
    semantic.set_embedder(None)
