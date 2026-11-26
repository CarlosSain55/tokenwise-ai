"""Integration tests for HACO quality diagnostics API."""

from fastapi.testclient import TestClient

from app.main import app


def select(client, query, contexts, budget):
    return client.post(
        "/api/v1/context/select",
        json={
            "query": query,
            "contexts": contexts,
            "model": "gpt-4o-mini",
            "token_budget": budget,
        },
    )


def test_quality_diagnostics_returned():
    with TestClient(app) as client:
        response = select(
            client,
            "Python async functions",
            [
                "Python async functions use await.",
                "CSS controls website layout.",
            ],
            100,
        )

    assert response.status_code == 200
    data = response.json()

    assert data["query_term_coverage"] == 100.0
    assert data["missing_query_terms"] == []
    assert data["relevant_excluded_indices"] == []
    assert data["review_required"] is False


def test_excluded_relevant_context_is_flagged():
    with TestClient(app) as client:
        response = select(
            client,
            "Python async",
            [
                "Python async functions use await.",
                "Python async tasks use event loops.",
            ],
            1,
        )

    assert response.status_code == 200
    data = response.json()

    assert data["review_required"] is True
    assert data["relevant_excluded_indices"]


def test_quality_warnings_are_returned():
    with TestClient(app) as client:
        response = select(
            client,
            "Python",
            ["Unrelated CSS documentation."],
            50,
        )

    assert response.status_code == 200
    data = response.json()

    assert data["review_required"] is True
    assert data["quality_warnings"]
