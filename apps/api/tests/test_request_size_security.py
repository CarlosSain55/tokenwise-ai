"""Regression tests for HTTP request size protection."""

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.middleware.request_size import RequestSizeLimitMiddleware


@pytest.fixture
def client():
    app = FastAPI()
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=100)

    @app.post("/echo")
    async def echo(request: Request):
        return {"size": len(await request.body())}

    return TestClient(app)


def test_small_request_is_allowed(client):
    response = client.post("/echo", content=b"hello")
    assert response.status_code == 200
    assert response.json()["size"] == 5


def test_oversized_request_is_rejected(client):
    response = client.post("/echo", content=b"A" * 101)
    assert response.status_code == 413


def test_request_at_exact_limit_is_allowed(client):
    response = client.post("/echo", content=b"A" * 100)
    assert response.status_code == 200


def test_streamed_request_without_content_length(client):
    def chunks():
        yield b"A" * 60
        yield b"B" * 41

    response = client.post(
        "/echo",
        content=chunks(),
    )

    assert response.status_code == 413


def test_empty_body_is_allowed(client):
    response = client.post("/echo", content=b"")
    assert response.status_code == 200
