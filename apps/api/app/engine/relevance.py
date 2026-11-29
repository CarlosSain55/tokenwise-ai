"""Sentence relevance to the prompt's main instruction (BM25 + optional embeddings).

1. Split the prose of the prompt into sentences (code is never analysed).
2. Find the instruction sentences: questions, imperatives ("Write...", "Explain...")
   and requests ("I want you to...", "Could you..."). The first sentence is used
   when none is found.
3. Protect constraint sentences ("Always...", "Do not...", "at most 100 words"):
   removing a rule changes the answer, so they are never flagged.
4. Score every other sentence against the instructions with BM25 (shared stemmed
   content words) and, when available, sentence-embedding cosine similarity.
5. A sentence that matches on neither is flagged ``low_relevance``, unless the
   sentence before it in the same paragraph is relevant: it then continues that
   topic ("Article: Remote work grew. Many firms now offer hybrid schedules.").

Advisory only: nothing is removed. Off-topic by words and embeddings does not prove
the sentence is unnecessary (background facts rarely share words with the task).
"""

import re
from dataclasses import dataclass
from typing import Literal

from app.engine import semantic
from app.engine.bm25 import rank_documents
from app.engine.compression import SENTENCE_SPLIT, is_code_line, split_segments
from app.engine.text import NEGATIONS, relevance_terms, tokenize

Role = Literal["instruction", "constraint", "related", "low_relevance"]
Reason = Literal[
    "instruction", "constraint", "shared_words", "similar_meaning", "continues_topic", "none"
]

MAX_SENTENCES = 200
# Cosine at or above this counts as "related by meaning" (bge-small scale).
DEFAULT_SEMANTIC_THRESHOLD = 0.62

_LABEL = re.compile(r"^\s*(?:[-*+]|\d+[.)]|#{1,6})?\s*(?:[\w ]{1,20}:\s+)?")

_IMPERATIVES = frozenset(
    [
        "write",
        "summarize",
        "summarise",
        "explain",
        "describe",
        "translate",
        "list",
        "create",
        "generate",
        "give",
        "tell",
        "find",
        "fix",
        "review",
        "rewrite",
        "answer",
        "compare",
        "analyze",
        "analyse",
        "suggest",
        "draft",
        "make",
        "convert",
        "calculate",
        "help",
        "check",
        "identify",
        "classify",
        "extract",
        "provide",
        "show",
        "design",
        "plan",
        "outline",
        "edit",
        "improve",
        "correct",
        "evaluate",
        "recommend",
        "propose",
        "prepare",
        "compose",
        "build",
        "implement",
        "refactor",
        "debug",
        "test",
        "name",
        "define",
    ]
)
_REQUEST = re.compile(
    r"\b(?:(?:could|can|would|will) you|i (?:want|need|would like|'d like)|like you to"
    r"|help me|your task|you are to|i am asking)\b",
    re.IGNORECASE,
)
_CONSTRAINT_WORDS = frozenset(
    [
        "must",
        "should",
        "always",
        "never",
        "only",
        "avoid",
        "ensure",
        "required",
        "require",
        "requirement",
        "limit",
        "maximum",
        "minimum",
        "exactly",
        "format",
        "words",
        "characters",
        "sentences",
        "bullet",
        "bullets",
        "json",
        "tone",
    ]
)
_CONSTRAINT_PHRASE = re.compile(r"\b(?:at (?:most|least)|no more than|up to)\b", re.IGNORECASE)


@dataclass(frozen=True)
class SentenceScore:
    line: int  # 1-based line in the analysed text
    text: str
    role: Role
    reason: Reason
    bm25_score: float = 0.0
    semantic_score: float | None = None


@dataclass(frozen=True)
class RelevanceReport:
    instruction: str
    method: Literal["lexical", "hybrid"]
    sentences: list[SentenceScore]

    @property
    def low_relevance(self) -> list[SentenceScore]:
        return [s for s in self.sentences if s.role == "low_relevance"]


@dataclass
class _Sentence:
    line: int
    paragraph: int
    text: str


def _sentences(text: str) -> list[_Sentence]:
    """Prose sentences with their line and paragraph; code and blank lines split paragraphs."""
    found: list[_Sentence] = []
    line_number, paragraph = 0, 0
    for is_code, lines in split_segments(text.replace("\r\n", "\n")):
        paragraph += 1
        for line in lines:
            line_number += 1
            if is_code or not line.strip():
                paragraph += 1
                continue
            if is_code_line(line) or "`" in line:
                continue
            for sentence in SENTENCE_SPLIT.split(line.strip()):
                if len(tokenize(sentence)) >= 2:
                    found.append(_Sentence(line_number, paragraph, sentence.strip()))
    return found[:MAX_SENTENCES]


def is_instruction(sentence: str) -> bool:
    body = _LABEL.sub("", sentence, count=1)
    words = tokenize(body)
    return (
        sentence.rstrip().endswith("?")
        or bool(words and words[0] in _IMPERATIVES)
        or bool(_REQUEST.search(sentence))
    )


def is_constraint(sentence: str) -> bool:
    words = set(tokenize(sentence))
    return bool(words & (NEGATIONS | _CONSTRAINT_WORDS)) or bool(
        _CONSTRAINT_PHRASE.search(sentence)
    )


def analyze_relevance(
    text: str, semantic_threshold: float = DEFAULT_SEMANTIC_THRESHOLD
) -> RelevanceReport | None:
    """Score each sentence against the instruction. None when there is nothing to compare."""
    sentences = _sentences(text)
    if len(sentences) < 2:
        return None

    instructions = [s for s in sentences if is_instruction(s.text)] or sentences[:1]
    instruction_ids = {id(s) for s in instructions}
    query = " ".join(s.text for s in instructions)
    if not relevance_terms(query):
        return None  # e.g. "Help me?": no content word to compare against

    candidates = [
        s for s in sentences if id(s) not in instruction_ids and not is_constraint(s.text)
    ]
    bm25 = {r.index: r.score for r in rank_documents(query, [s.text for s in candidates])}
    embedder = semantic.get_embedder()
    cosines = embedder.similarities(query, [s.text for s in candidates]) if embedder else None

    scored: dict[int, SentenceScore] = {}
    for index, sentence in enumerate(candidates):
        cosine = round(cosines[index], 4) if cosines is not None else None
        score = bm25.get(index, 0.0)
        reason: Reason = (
            "shared_words"
            if score > 0
            else "similar_meaning"
            if cosine is not None and cosine >= semantic_threshold
            else "none"
        )
        scored[id(sentence)] = SentenceScore(
            sentence.line,
            sentence.text,
            "related" if reason != "none" else "low_relevance",
            reason,
            score,
            cosine,
        )

    results: list[SentenceScore] = []
    previous_relevant: tuple[int, bool] = (-1, False)  # (paragraph, relevant)
    for sentence in sentences:
        if id(sentence) in instruction_ids:
            item = SentenceScore(sentence.line, sentence.text, "instruction", "instruction")
        elif id(sentence) not in scored:
            item = SentenceScore(sentence.line, sentence.text, "constraint", "constraint")
        else:
            item = scored[id(sentence)]
            if item.role == "low_relevance" and previous_relevant == (sentence.paragraph, True):
                item = SentenceScore(
                    item.line, item.text, "related", "continues_topic",
                    item.bm25_score, item.semantic_score,
                )  # fmt: skip
        results.append(item)
        previous_relevant = (sentence.paragraph, item.role != "low_relevance")

    return RelevanceReport(
        instruction=query,
        method="hybrid" if cosines is not None else "lexical",
        sentences=results,
    )
