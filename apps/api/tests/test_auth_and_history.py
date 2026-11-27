"""Sign-in tokens, per-user history, Claude access rules and migrations."""

import time

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.core.config import settings
from app.db.migrate import upgrade_to_head
from app.engine import claude_tokens
from app.main import app


def make_token(sub="github:42", email="a@example.com", name="Ada", **overrides) -> str:
    now = int(time.time())
    claims = {
        "sub": sub,
        "email": email,
        "name": name,
        "iss": settings.api_token_issuer,
        "aud": settings.api_token_audience,
        "iat": now,
        "exp": now + 600,
    }
    claims.update(overrides)
    return jwt.encode(claims, settings.api_token_secret, algorithm="HS256")


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


RUN = {
    "model": "gpt-4o-mini",
    "level": "balanced",
    "original_tokens": 66,
    "optimized_tokens": 35,
    "saved_tokens": 31,
    "reduction_percentage": 46.97,
}


def test_me_requires_login(client):
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "LOGIN_REQUIRED"


def test_me_creates_user_on_first_visit(client):
    response = client.get("/api/v1/me", headers=auth(make_token(sub="google:first")))
    assert response.status_code == 200
    assert response.json()["email"] == "a@example.com"


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        jwt.encode({"sub": "x", "exp": 1, "iat": 1}, "w" * 40, algorithm="HS256"),
    ],
)
def test_invalid_tokens_are_rejected(client, token):
    response = client.get("/api/v1/me", headers=auth(token))
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "INVALID_TOKEN"


def test_expired_and_wrong_audience_tokens_are_rejected(client):
    expired = make_token(exp=int(time.time()) - 10)
    wrong_aud = make_token(aud="someone-else")
    for token in (expired, wrong_aud):
        assert client.get("/api/v1/me", headers=auth(token)).status_code == 401


def test_history_crud_is_private_per_user(client):
    alice, bob = auth(make_token(sub="github:alice")), auth(make_token(sub="github:bob"))

    created = client.post(
        "/api/v1/me/history",
        headers=alice,
        json={"runs": [RUN, {**RUN, "original_text": "a b", "optimized_text": "a"}]},
    )
    assert created.status_code == 201
    ids = [run["id"] for run in created.json()]

    assert len(client.get("/api/v1/me/history", headers=alice).json()) == 2
    assert client.get("/api/v1/me/history", headers=bob).json() == []

    # Bob cannot delete Alice's run.
    assert client.delete(f"/api/v1/me/history/{ids[0]}", headers=bob).status_code == 404
    assert client.delete(f"/api/v1/me/history/{ids[0]}", headers=alice).status_code == 204
    assert len(client.get("/api/v1/me/history", headers=alice).json()) == 1

    assert client.delete("/api/v1/me/history", headers=alice).status_code == 204
    assert client.get("/api/v1/me/history", headers=alice).json() == []


def test_history_validation(client):
    headers = auth(make_token(sub="github:validator"))
    assert client.post("/api/v1/me/history", headers=headers, json={"runs": []}).status_code == 422
    too_many = {"runs": [RUN] * 51}
    assert client.post("/api/v1/me/history", headers=headers, json=too_many).status_code == 422


class FakeAnthropic:
    def __init__(self):
        self.messages = self

    def count_tokens(self, model, messages):
        class Result:
            input_tokens = len(messages[0]["content"].split()) + 5

        return Result()


def test_claude_requires_login_when_available(client):
    claude_tokens.set_client(FakeAnthropic())
    body = {"prompt": "Please explain recursion.", "model": "claude-haiku-5-5"}

    guest = client.post("/api/v1/optimization/analyze", json=body)
    assert guest.status_code == 401
    assert guest.json()["detail"]["code"] == "LOGIN_REQUIRED"

    signed_in = client.post("/api/v1/optimization/analyze", json=body, headers=auth(make_token()))
    assert signed_in.status_code == 200

    models = client.get("/api/v1/models").json()
    haiku = next(m for m in models["models"] if m["id"] == "claude-haiku-5-5")
    assert haiku["requires_login"] is True and haiku["available"] is True
    assert models["auth_enabled"] is True


def test_guest_can_use_local_models(client):
    response = client.post("/api/v1/optimization/analyze", json={"prompt": "Hello there."})
    assert response.status_code == 200


def test_token_count_endpoint(client):
    response = client.post("/api/v1/tokens/count", json={"text": "hello world"})
    assert response.status_code == 200
    assert response.json()["tokens"] == 2
    assert client.post("/api/v1/tokens/count", json={"text": "a\x00"}).status_code == 422


def test_models_include_prices(client):
    models = client.get("/api/v1/models").json()
    assert models["prices_as_of"]
    assert all(m["input_price_per_million"] > 0 for m in models["models"])


def test_migrations_are_idempotent_and_adopt_existing_tables(tmp_path):
    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    # Simulate a database created before migrations existed.
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE analysis_runs (id INTEGER PRIMARY KEY, created_at DATETIME, "
            "feature VARCHAR(20), model VARCHAR(80), strategy VARCHAR(80), "
            "original_tokens INTEGER, optimized_tokens INTEGER, saved_tokens INTEGER, "
            "reduction_percentage FLOAT)"
        )
    upgrade_to_head(url)
    upgrade_to_head(url)  # second run is a no-op
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {"analysis_runs", "users", "user_runs", "alembic_version"} <= tables


# ---------------------------------------------------------------- admin-only data


def test_stats_are_admin_only(client):
    assert client.get("/api/v1/stats").status_code == 401  # guest
    normal = auth(make_token(sub="github:normal", email="someone@example.com"))
    forbidden = client.get("/api/v1/stats", headers=normal)
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"]["code"] == "ADMIN_ONLY"
    admin = auth(make_token(sub="github:admin2", email="admin@example.com"))
    assert client.get("/api/v1/stats", headers=admin).status_code == 200


def test_admin_emails_are_case_insensitive(client):
    boss = auth(make_token(sub="google:boss", email="boss@EXAMPLE.com"))
    assert client.get("/api/v1/stats", headers=boss).status_code == 200


def test_me_reports_admin_flag(client):
    admin = client.get(
        "/api/v1/me", headers=auth(make_token(sub="github:a3", email="admin@example.com"))
    )
    normal = client.get(
        "/api/v1/me", headers=auth(make_token(sub="github:n3", email="n@example.com"))
    )
    assert admin.json()["is_admin"] is True
    assert normal.json()["is_admin"] is False
