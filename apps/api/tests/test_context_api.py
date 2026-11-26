"""API tests for HACO context selection."""

from fastapi.testclient import TestClient

from app.main import app


def test_context_selection_endpoint():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Python async functions",
                "contexts": [
                    "Database indexing improves SQL performance.",
                    "Python async functions use await.",
                    "Python event loops schedule coroutines.",
                ],
                "model": "gpt-4o-mini",
                "token_budget": 100,
            },
        )

    assert response.status_code == 200
    data = response.json()

    assert data["used_tokens"] <= 100
    assert data["model"] == "gpt-4o-mini"

    all_items = data["selected_contexts"] + data["excluded_contexts"]
    assert sorted(item["index"] for item in all_items) == [0, 1, 2]


def test_invalid_budget_returns_422():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Python",
                "contexts": ["Python functions."],
                "token_budget": 0,
            },
        )

    assert response.status_code == 422


def test_blank_query_returns_422():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "   ",
                "contexts": ["Python functions."],
                "token_budget": 100,
            },
        )

    assert response.status_code == 422
