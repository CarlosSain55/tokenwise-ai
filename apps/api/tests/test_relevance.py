"""BM25 sentence relevance to the prompt's instruction (advisory, with protection)."""

import pytest

from app.engine import semantic
from app.engine.relevance import analyze_relevance, is_constraint, is_instruction
from app.features.optimization.schemas import OptimizationRequest
from app.features.optimization.service import analyze_prompt


class TableEmbedder:
    """Cosine from a table keyed by sentence; 0.3 for anything unlisted."""

    def __init__(self, table: dict[str, float]):
        self.table = table

    def similarities(self, query, documents):
        return [self.table.get(doc, 0.3) for doc in documents]

    def pairwise(self, texts):
        return [[1.0 if a == b else 0.3 for b in texts] for a in texts]


def roles(report):
    return {s.text: (s.role, s.reason) for s in report.sentences}


@pytest.mark.parametrize(
    "sentence",
    [
        "Explain how Python decorators work.",
        "What is the capital of Japan?",
        "Question: summarize the article below.",
        "- Write a haiku about rain.",
        "I want you to draft an email to my manager.",
    ],
)
def test_instruction_detection(sentence):
    assert is_instruction(sentence)


@pytest.mark.parametrize(
    "sentence",
    [
        "Always answer in English.",
        "Do not use jargon.",
        "Keep it under 100 words.",
        "Use at most three bullet points.",
    ],
)
def test_constraint_detection(sentence):
    assert is_constraint(sentence)


def test_off_topic_sentence_is_flagged_and_rules_are_protected():
    report = analyze_relevance(
        "Explain how Python decorators work with a simple example.\n\n"
        "By the way, my cat is called Milo and he loves sleeping on my keyboard.\n\n"
        "Keep the answer under 150 words."
    )
    result = roles(report)
    assert result["Explain how Python decorators work with a simple example."][0] == "instruction"
    assert result["Keep the answer under 150 words."] == ("constraint", "constraint")
    cat = "By the way, my cat is called Milo and he loves sleeping on my keyboard."
    assert result[cat] == ("low_relevance", "none")
    assert [s.line for s in report.low_relevance] == [3]


def test_sentence_sharing_words_with_instruction_is_related():
    report = analyze_relevance(
        "Summarize the article below.\n\nArticle: Remote work has grown rapidly since 2020."
    )
    item = next(s for s in report.sentences if s.text.startswith("Article"))
    assert item.role == "related" and item.reason == "shared_words" and item.bm25_score > 0


def test_following_sentence_in_same_paragraph_continues_the_topic():
    report = analyze_relevance(
        "Summarize the article below.\n\n"
        "Article: Remote work has grown. Many firms now offer hybrid schedules."
    )
    assert roles(report)["Many firms now offer hybrid schedules."] == (
        "related",
        "continues_topic",
    )


def test_embeddings_rescue_a_related_sentence_without_shared_words():
    sentence = "Event loops schedule coroutines cooperatively."
    semantic.set_embedder(TableEmbedder({sentence: 0.8}))
    report = analyze_relevance(f"Explain async functions in Python.\n\n{sentence}")
    assert report.method == "hybrid"
    assert roles(report)[sentence] == ("related", "similar_meaning")


def test_code_is_never_analysed():
    report = analyze_relevance(
        "Review this code for bugs.\n\n```python\nprint('my cat is named Milo')\n```\n\n"
        "My cat is named Milo."
    )
    texts = [s.text for s in report.sentences]
    assert "print('my cat is named Milo')" not in texts
    assert "My cat is named Milo." in texts


def test_single_sentence_has_nothing_to_compare():
    assert analyze_relevance("Explain Python decorators.") is None


def test_service_reports_relevance_without_removing_anything():
    prompt = (
        "Explain how Python decorators work.\n\n"
        "My cat is called Milo and he loves sleeping on my keyboard."
    )
    result = analyze_prompt(OptimizationRequest(prompt=prompt, level="aggressive"))
    assert "Milo" in result.optimized_text  # advisory only
    assert result.relevance is not None
    assert result.relevance.low_relevance_count == 1
    flagged = [s for s in result.relevance.sentences if s.role == "low_relevance"]
    assert flagged[0].line == 3
