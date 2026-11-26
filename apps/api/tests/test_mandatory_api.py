"""Integration tests for mandatory context protection."""

from fastapi.testclient import TestClient

from app.engine.tokenizer import count_tokens
from app.main import app

MODEL = "gpt-4o-mini"
RESTRICTION = "Do not use external libraries in this project."


def test_mandatory_context_is_retained():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Explain Python functions",
                "contexts": [
                    "Python functions organize reusable code.",
                    RESTRICTION,
                ],
                "model": MODEL,
                "token_budget": 100,
                "mandatory_indices": [1],
            },
        )

    assert response.status_code == 200
    data = response.json()

    assert RESTRICTION in data["selected_text"]
    assert RESTRICTION in data["optimized_prompt"]
    assert 1 in [item["index"] for item in data["selected_contexts"]]


def test_insufficient_budget_returns_409():
    required = count_tokens(RESTRICTION, MODEL)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Explain Python",
                "contexts": [RESTRICTION],
                "model": MODEL,
                "token_budget": max(1, required - 1),
                "mandatory_indices": [0],
            },
        )

    assert response.status_code == 409
    detail = response.json()["detail"]

    assert detail["code"] == "MANDATORY_BUDGET_INSUFFICIENT"
    assert detail["mandatory_tokens_required"] == required


def test_invalid_mandatory_index_returns_422():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Python functions",
                "contexts": ["Python functions are reusable."],
                "token_budget": 50,
                "mandatory_indices": [9],
            },
        )

    assert response.status_code == 422


def test_existing_requests_remain_supported():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Python functions",
                "contexts": ["Python functions are reusable."],
                "token_budget": 50,
            },
        )

    assert response.status_code == 200
