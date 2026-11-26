"""Security regression tests for API rate limiting."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware.rate_limit import RateLimitMiddleware


def build_client(max_requests=3):
    app = FastAPI()
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=max_requests,
        window_seconds=60,
    )

    @app.post("/api/v1/optimization/analyze")
    def analyze():
        return {"status": "ok"}

    @app.get("/api/v1/health")
    def health():
        return {"status": "healthy"}

    return TestClient(app)


def test_requests_within_limit():
    with build_client() as client:
        for _ in range(3):
            response = client.post("/api/v1/optimization/analyze")
            assert response.status_code == 200


def test_limit_exceeded():
    with build_client() as client:
        for _ in range(3):
            client.post("/api/v1/optimization/analyze")

        response = client.post("/api/v1/optimization/analyze")

        assert response.status_code == 429
        assert int(response.headers["Retry-After"]) >= 1


def test_health_endpoint_not_limited():
    with build_client() as client:
        for _ in range(10):
            response = client.get("/api/v1/health")
            assert response.status_code == 200
