"""Shared text normalization for lexical relevance.

``tokenize`` keeps every word (used by Jaccard similarity). ``relevance_terms``
drops stopwords and applies light stemming so "libraries" matches "library" and
"Explain how X works" focuses on X.
"""

import re

_WORD = re.compile(r"\b\w+\b")

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "then",
        "else",
        "of",
        "to",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "from",
        "into",
        "onto",
        "about",
        "as",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "am",
        "do",
        "does",
        "did",
        "done",
        "doing",
        "have",
        "has",
        "had",
        "having",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "he",
        "she",
        "it",
        "its",
        "they",
        "them",
        "their",
        "this",
        "that",
        "these",
        "those",
        "what",
        "which",
        "who",
        "whom",
        "whose",
        "when",
        "where",
        "why",
        "how",
        "can",
        "could",
        "should",
        "would",
        "will",
        "shall",
        "may",
        "might",
        "must",
        "please",
        "kindly",
        "explain",
        "describe",
        "tell",
        "show",
        "give",
        "list",
        "write",
        "provide",
        "help",
        "want",
        "need",
        "like",
        "also",
        "just",
        "very",
        "really",
        "so",
        "such",
        "than",
        "too",
        "more",
        "most",
        "some",
        "any",
        "all",
        "each",
        "other",
    ]
)


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, in order."""
    return _WORD.findall(text.casefold())


# ---------------------------------------------------------------- stemming

_SUFFIXES = (
    ("ational", "ate"),
    ("ization", "ize"),
    ("iveness", "ive"),
    ("fulness", "ful"),
    ("ousness", "ous"),
    ("ies", "y"),
    ("ied", "y"),
    ("ing", ""),
    ("ed", ""),
    ("es", ""),
    ("s", ""),
)


def stem(word: str) -> str:
    """Light English suffix stripping; conservative so short words stay intact."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix, replacement in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            if suffix == "s" and word.endswith(("ss", "us", "is")):
                return word
            return word[: -len(suffix)] + replacement
    return word


def relevance_terms(text: str) -> list[str]:
    """Stemmed content words used for BM25."""
    return [stem(word) for word in tokenize(text) if word not in STOPWORDS]


NEGATIONS = frozenset({"not", "no", "never", "don", "dont", "without", "except", "avoid", "nor"})


def negation_mismatch(first: str, second: str) -> bool:
    """True when one text negates and the other does not (possible opposite meaning)."""
    return bool(NEGATIONS & set(tokenize(first))) != bool(NEGATIONS & set(tokenize(second)))
