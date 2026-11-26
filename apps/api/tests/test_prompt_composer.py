"""Tests for HACO complete prompt composition and token savings."""

from fastapi.testclient import TestClient

from app.engine.composer import compose_prompt
from app.engine.tokenizer import count_tokens
from app.main import app

MODEL = "gpt-4o-mini"


def test_composer_preserves_query_and_context():
    prompt = compose_prompt(
        "Explain Python async functions",
        ["Python uses async and await.", "Event loops schedule tasks."],
    )

    assert "Explain Python async functions" in prompt
    assert "Python uses async and await." in prompt
    assert "Event loops schedule tasks." in prompt


def test_composer_handles_empty_context():
    prompt = compose_prompt("Explain Python.", [])

    assert prompt == "USER QUERY:\nExplain Python."
    assert "RELEVANT CONTEXT:" not in prompt


def test_api_measures_complete_prompt():
    contexts = [
        "Database indexing improves SQL performance.",
        "Python async functions use async and await.",
        "CSS controls website styling.",
        "Python event loops schedule coroutines.",
    ]

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Explain Python async functions",
                "contexts": contexts,
                "model": MODEL,
                "token_budget": 50,
            },
        )

    assert response.status_code == 200

    data = response.json()

    original = compose_prompt(
        "Explain Python async functions",
        contexts,
    )

    assert data["original_prompt_tokens"] == count_tokens(original, MODEL)

    assert data["optimized_prompt_tokens"] == count_tokens(data["optimized_prompt"], MODEL)

    assert data["prompt_tokens_saved"] == (
        data["original_prompt_tokens"] - data["optimized_prompt_tokens"]
    )

    assert data["optimized_prompt"].startswith("USER QUERY:\nExplain Python async functions")


def test_complete_prompt_preserves_original_context_order():
    contexts = [
        "Python syntax.",
        "Python async and await.",
        "Python event loops.",
    ]

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={
                "query": "Python async event loops",
                "contexts": contexts,
                "model": MODEL,
                "token_budget": 100,
            },
        )

    assert response.status_code == 200

    data = response.json()
    indices = sorted(item["index"] for item in data["selected_contexts"])

    expected = compose_prompt(
        "Python async event loops",
        [contexts[index] for index in indices],
    )

    assert data["optimized_prompt"] == expected
