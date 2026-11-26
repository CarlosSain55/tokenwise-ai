"""Verify measured token savings in the Context Selection API."""

import pytest
from fastapi.testclient import TestClient

from app.engine.tokenizer import count_tokens
from app.main import app

MODEL = "gpt-4o-mini"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_token_savings_are_accurate(client):
    contexts = [
        "Database indexing improves SQL performance.",
        "Python async functions use async and await.",
        "CSS controls website styling.",
        "Python event loops schedule coroutines.",
    ]

    response = client.post(
        "/api/v1/context/select",
        json={
            "query": "Python async functions",
            "contexts": contexts,
            "model": MODEL,
            "token_budget": 50,
        },
    )

    assert response.status_code == 200
    data = response.json()

    original_text = "\n\n".join(contexts)

    assert data["original_context_tokens"] == count_tokens(original_text, MODEL)

    assert data["optimized_context_tokens"] == count_tokens(data["selected_text"], MODEL)

    assert data["saved_tokens"] == (
        data["original_context_tokens"] - data["optimized_context_tokens"]
    )

    assert data["optimized_context_tokens"] <= 50


def test_reduction_percentage_formula(client):
    response = client.post(
        "/api/v1/context/select",
        json={
            "query": "Python async",
            "contexts": [
                "Python async functions use await.",
                "Unrelated database documentation.",
            ],
            "model": MODEL,
            "token_budget": 20,
        },
    )

    assert response.status_code == 200
    data = response.json()

    original = data["original_context_tokens"]
    saved = data["saved_tokens"]

    expected = round(saved / original * 100, 2) if original else 0

    assert data["reduction_percentage"] == pytest.approx(expected)
