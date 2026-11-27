"""Production readiness: start-up checks, headers, safe errors, readiness, DB URLs."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import LOCAL_NETWORK_ORIGIN_REGEX, Settings
from app.main import UnsafeConfiguration, app, create_app

STRONG = "x" * 40


def prod(**overrides) -> Settings:
    values = {
        "environment": "production",
        "cors_origins": "https://tokenwise.example",
        "api_token_secret": STRONG,
        "database_url": "postgres://u:p@db.example:5432/app",
        "trust_proxy_headers": True,
        "semantic_ranking": False,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


# ---------------------------------------------------------------- start-up checks


def test_safe_production_settings_start():
    create_app(prod())  # must not raise


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"cors_origins": "http://localhost:3000"}, "https://"),
        ({"cors_origins": ""}, "CORS_ORIGINS is empty"),
        ({"api_token_secret": "short"}, "API_TOKEN_SECRET"),
        ({"rate_limit_backend": "redis", "redis_url": None}, "REDIS_URL"),
    ],
)
def test_unsafe_production_settings_refuse_to_start(overrides, message):
    with pytest.raises(UnsafeConfiguration, match=message):
        create_app(prod(**overrides))


def test_production_warnings_do_not_block():
    errors, warnings = prod(
        database_url="sqlite:///x.db", trust_proxy_headers=False
    ).production_problems()
    assert errors == []
    assert any("SQLite" in w for w in warnings)
    assert any("TRUST_PROXY_HEADERS" in w for w in warnings)


def test_development_is_never_blocked():
    create_app(Settings(_env_file=None, cors_origins="", api_token_secret="short"))


# ---------------------------------------------------------------- CORS defaults


def test_local_network_cors_only_in_development():
    assert Settings(_env_file=None).effective_cors_origin_regex == LOCAL_NETWORK_ORIGIN_REGEX
    assert prod().effective_cors_origin_regex is None
    assert prod(cors_origin_regex=r"^https://.*\.example$").effective_cors_origin_regex
    assert Settings(_env_file=None, cors_origin_regex="").effective_cors_origin_regex is None


def test_production_app_rejects_local_network_origins():
    with TestClient(create_app(prod())) as client:
        allowed = client.get("/api/v1/health", headers={"Origin": "https://tokenwise.example"})
        local = client.get("/api/v1/health", headers={"Origin": "http://192.168.1.5:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "https://tokenwise.example"
    assert local.headers.get("access-control-allow-origin") is None


# ---------------------------------------------------------------- database URLs


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgres://u:p@h:5432/db", "postgresql+psycopg://u:p@h:5432/db"),
        ("postgresql://u:p@h/db?sslmode=require", "postgresql+psycopg://u:p@h/db?sslmode=require"),
        ("postgresql+psycopg://u@h/db", "postgresql+psycopg://u@h/db"),
        ("sqlite:///./x.db", "sqlite:///./x.db"),
        ("mysql+pymysql://u:p@h/db", "mysql+pymysql://u:p@h/db"),
    ],
)
def test_database_url_normalization(given, expected):
    assert Settings(_env_file=None, database_url=given).database_url == expected


# ---------------------------------------------------------------- headers and errors


def test_security_headers_on_every_response():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "strict-transport-security" not in response.headers  # development


def test_hsts_in_production_and_no_store_for_account_data():
    with TestClient(create_app(prod())) as client:
        health = client.get("/api/v1/health")
        me = client.get("/api/v1/me")
    assert "max-age" in health.headers["strict-transport-security"]
    assert me.headers["cache-control"] == "no-store"


def test_unexpected_errors_are_generic_json_and_readable_cross_origin():
    broken = create_app(prod())

    @broken.get("/api/v1/boom")
    def boom():
        raise RuntimeError("secret internal detail: password=hunter2")

    with TestClient(broken, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/boom", headers={"Origin": "https://tokenwise.example"})
    assert response.status_code == 500
    body = response.json()
    assert body["detail"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in response.text and "RuntimeError" not in response.text
    # The browser can read it (CORS headers present), unlike the framework's own 500.
    assert response.headers.get("access-control-allow-origin") == "https://tokenwise.example"


def test_readiness_checks_the_database():
    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_api_docs_are_hidden_in_production():
    with TestClient(create_app(prod())) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404, path
    with TestClient(app) as client:  # development keeps them
        assert client.get("/openapi.json").status_code == 200
