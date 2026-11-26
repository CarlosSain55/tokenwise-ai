"""Tests for the model registry and token counting."""

import pytest
import tiktoken
from fastapi.testclient import TestClient

from app.engine import claude_tokens
from app.engine.models import MODELS, get_model
from app.engine.tokenizer import SUPPORTED_MODELS, count_many, count_tokens, percentage
from app.main import app


def test_registry_ids_are_unique_and_supported():
    ids = [model.id for model in MODELS]
    assert len(ids) == len(set(ids))
    assert SUPPORTED_MODELS == frozenset(ids)


@pytest.mark.parametrize("model", [m.id for m in MODELS if m.encoding])
def test_local_models_match_tiktoken(model):
    expected = tiktoken.encoding_for_model(model).encode_ordinary("hello world")
    assert count_tokens("hello world", model) == len(expected)


def test_unsupported_model_is_rejected():
    with pytest.raises(ValueError):
        count_tokens("hello", "not-a-model")


@pytest.mark.parametrize(
    ("part", "whole", "expected"),
    [(1, 4, 25.0), (0, 10, 0.0), (5, 0, 0.0), (1, 3, 33.33)],
)
def test_percentage(part, whole, expected):
    assert percentage(part, whole) == expected


class FakeAnthropic:
    """Counts words + a fixed 7-token message wrapper, like a real count_tokens call."""

    def __init__(self):
        self.calls = 0
        self.messages = self

    def count_tokens(self, model, messages):
        self.calls += 1
        text = messages[0]["content"]

        class Result:
            input_tokens = len(text.split()) + 7

        return Result()


def test_claude_counts_subtract_message_overhead_and_cache():
    fake = FakeAnthropic()
    claude_tokens.set_client(fake)
    assert count_tokens("one two three", "claude-opus-5-5") == 3
    calls = fake.calls
    assert count_tokens("one two three", "claude-opus-5-5") == 3
    assert fake.calls == calls  # cached
    assert count_tokens("   ", "claude-opus-5-5") == 0
    assert count_many(["a b", "c d e"], "claude-opus-5-5") == [2, 3]


def test_claude_without_key_is_unavailable():
    with pytest.raises(claude_tokens.TokenCountUnavailable):
        count_tokens("hello", "claude-opus-5-5")


def test_models_endpoint_lists_registry():
    with TestClient(app) as client:
        data = client.get("/api/v1/models").json()
    ids = [m["id"] for m in data["models"]]
    assert ids == [m.id for m in MODELS]
    claude = next(m for m in data["models"] if m["id"] == "claude-opus-5-5")
    assert claude["available"] is False and claude["counting"] == "remote"
    assert data["default_model"] in ids
    assert get_model(data["default_model"]).encoding


def test_claude_model_rejected_without_key_and_accepted_with_it():
    with TestClient(app) as client:
        body = {"prompt": "Hello there.", "model": "claude-sonnet-5-5"}
        assert client.post("/api/v1/optimization/analyze", json=body).status_code == 422

        claude_tokens.set_client(FakeAnthropic())
        from tests.test_auth_and_history import auth, make_token

        response = client.post(
            "/api/v1/optimization/analyze", json=body, headers=auth(make_token())
        )
        assert response.status_code == 200
        assert response.json()["model"] == "claude-sonnet-5-5"
