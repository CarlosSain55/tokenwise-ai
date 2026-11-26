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
