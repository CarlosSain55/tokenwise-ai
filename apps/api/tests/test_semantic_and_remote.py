"""Meaning-based similarity hints with a fake embedder."""

from app.engine import semantic
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt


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


def test_semantic_similar_lines_flag_opposite_meaning():
    a, b = "Allow external libraries.", "Do not allow external libraries."
    semantic.set_embedder(FakeEmbedder({}, {(a, b): 0.92}))
    result = analyze_prompt(OptimizationRequest(prompt=f"{a}\n{b}"))
    assert result.optimized_text == f"{a}\n{b}"  # never auto-removed
    finding = result.similarity_matches[0]
    assert finding.opposite_meaning_risk is True
