"""Security tests for browser cross-origin access."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API_PATH = "/api/v1/health"


def test_allowed_origin() -> None:
    """The configured frontend origin should be allowed."""

    response = client.get(
        API_PATH,
        headers={"Origin": "http://localhost:3000"},
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_untrusted_origin() -> None:
    """An unknown origin must not receive CORS permission."""

    response = client.get(
        API_PATH,
        headers={"Origin": "https://untrusted.example"},
    )

    assert response.headers.get("access-control-allow-origin") is None


def test_preflight_rejects_untrusted_origin() -> None:
    """Preflight requests from unknown origins are rejected."""

    response = client.options(
        API_PATH,
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400


import pytest


@pytest.mark.parametrize(
    "origin",
    [
        "http://192.168.56.1:3000",
        "http://10.0.0.5:3000",
        "http://172.20.1.2:3001",
        "http://127.0.0.1:3100",
        "http://localhost:4000",
    ],
)
def test_local_network_origins_are_allowed(origin) -> None:
    """The site opened via its 'Network:' address must reach the API."""
    response = client.get(API_PATH, headers={"Origin": origin})
    assert response.headers.get("access-control-allow-origin") == origin


@pytest.mark.parametrize(
    "origin",
    [
        "http://192.168.1.1.evil.com",
        "http://evil.com/192.168.1.1",
        "http://8.8.8.8:3000",
        "http://172.32.0.1:3000",
        "http://localhost.evil.com:3000",
    ],
)
def test_lookalike_and_public_origins_are_rejected(origin) -> None:
    response = client.get(API_PATH, headers={"Origin": origin})
    assert response.headers.get("access-control-allow-origin") is None
