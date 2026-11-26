"""Hybrid (meaning-based) ranking and remote-tokenizer budget selection, with fakes."""

import pytest
from fastapi.testclient import TestClient

from app.engine import claude_tokens, semantic
from app.engine.ranking import rank
from app.engine.token_budget import combine_contexts, select_contexts
from app.engine.tokenizer import count_tokens
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt
from app.main import app


class FakeEmbedder:
    """Similarity from a hand-written table; 0.3 for anything unlisted."""

    def __init__(self, table: dict[str, float], pairs: dict[tuple[str, str], float] | None = None):
        self.table = table
        self.pairs = pairs or {}

    def similarities(self, query, documents):
        return [self.table.get(doc, 0.3) for doc in documents]

    def pairwise(self, texts):
        return [
            [1.0 if a == b else self.pairs.get((a, b), self.pairs.get((b, a), 0.3)) for b in texts]
            for a in texts
        ]


CONTEXTS = [
    "External libraries provide reusable packages.",
    "Third-party dependencies are forbidden here.",
    "CSS defines visual layouts.",
]


def test_hybrid_finds_relevant_block_without_shared_words():
    embedder = FakeEmbedder({CONTEXTS[1]: 0.8, CONTEXTS[0]: 0.7, CONTEXTS[2]: 0.45})
    ranked, method = rank("Explain library rules", CONTEXTS, mode="auto", embedder=embedder)
    assert method == "hybrid"
    by_index = {item.index: item for item in ranked}
    assert by_index[1].relevant and by_index[1].bm25_score == 0
    assert not by_index[2].relevant


def test_selection_uses_hybrid_when_available():
    semantic.set_embedder(FakeEmbedder({CONTEXTS[1]: 0.8, CONTEXTS[0]: 0.5}))
    result = select_contexts(
        "Explain library rules", CONTEXTS, "gpt-4o-mini", 15, ranking_mode="auto"
    )
    assert result.ranking_method == "hybrid"
    assert 1 in result.selected_indices


def test_lexical_mode_ignores_embedder():
    semantic.set_embedder(FakeEmbedder({CONTEXTS[1]: 0.9}))
    _, method = rank("library", CONTEXTS, mode="lexical")
    assert method == "lexical"


def test_hybrid_mode_without_embedder_is_an_error():
    with pytest.raises(ValueError):
        rank("library", CONTEXTS, mode="hybrid")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/context/select",
            json={"query": "q", "contexts": ["q"], "token_budget": 10, "ranking": "hybrid"},
        )
    assert response.status_code == 422


def test_semantic_similar_lines_flag_opposite_meaning():
    a, b = "Allow external libraries.", "Do not allow external libraries."
    semantic.set_embedder(FakeEmbedder({}, {(a, b): 0.92}))
    result = analyze_prompt(OptimizationRequest(prompt=f"{a}\n{b}"))
    assert result.optimized_text == f"{a}\n{b}"  # never auto-removed
    finding = result.similarity_matches[0]
    assert finding.opposite_meaning_risk is True


class WordCounter:
    """Fake Claude count_tokens: one token per word plus a 5-token wrapper."""

    def __init__(self):
        self.calls = 0
        self.messages = self

    def count_tokens(self, model, messages):
        self.calls += 1

        class Result:
            input_tokens = len(messages[0]["content"].split()) + 5

        return Result()


def test_remote_budget_selection_is_exact_and_within_budget():
    counter = WordCounter()
    claude_tokens.set_client(counter)
    contexts = [
        "python async functions use await keywords",
        "python event loops schedule coroutines",
        "css layout",
        "python asyncio tasks run concurrently inside loops",
    ]
    result = select_contexts("python async loops", contexts, "claude-haiku-5-5", 12)
    combined = combine_contexts(contexts, result.selected_indices)
    assert result.used_tokens == count_tokens(combined, "claude-haiku-5-5")
    assert 0 < result.used_tokens <= 12
    # Planned with per-block counts, not one API call per candidate combination.
    assert counter.calls <= len(contexts) + 4
