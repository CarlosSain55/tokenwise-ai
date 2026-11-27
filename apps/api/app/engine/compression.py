"""Multi-step prompt compression with code protection.

Levels (each includes the previous):
  safe        whitespace cleanup + adjacent exact duplicate lines
  balanced    + repeated lines/sentences anywhere, filler and wordy phrases
  aggressive  + near-duplicate lines (word subset, same polarity), markdown emphasis

Never touched: fenced code blocks (``` / ~~~), inline `code` spans, indented or
code-looking lines. The caller must still verify that tokens actually went down.
"""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from app.engine.jaccard import jaccard_similarity
from app.engine.text import negation_mismatch, tokenize

Level = Literal["safe", "balanced", "aggressive"]
LEVELS: tuple[Level, ...] = ("safe", "balanced", "aggressive")

# Lines/sentences shorter than this are never deduplicated non-adjacently:
# short repeats ("Example:", "Output:") are usually structure, not redundancy.
MIN_DEDUP_WORDS = 3

RULE_DESCRIPTIONS = {
    "whitespace": "Trimmed trailing spaces, repeated spaces and extra blank lines",
    "adjacent_duplicate_lines": "Removed a line repeated immediately after itself",
    "repeated_lines": "Removed a line that already appeared earlier",
    "repeated_sentences": "Removed a sentence that already appeared earlier",
    "filler_phrases": (
        "Removed politeness/filler phrases (e.g. 'please', 'I would like you to', 'sila', "
        "'terima kasih')"
    ),
    "wordy_phrases": (
        "Shortened wordy phrases (e.g. 'in order to' -> 'to', 'dalam usaha untuk' -> 'untuk')"
    ),
    "near_duplicate_lines": "Removed a line whose words are all contained in an earlier line",
    "markdown_emphasis": "Removed **bold** / __emphasis__ markers",
}


@dataclass
class CompressionResult:
    text: str
    changes: Counter[str] = field(default_factory=Counter)
    removed_lines: int = 0


# --------------------------------------------------------------------------- segments

_FENCE = re.compile(r"^\s*(```|~~~)")
_CODE_HINT = re.compile(r"[{};]\s*$|=>|</?\w+[^>]*>|^\s*(def|class|function|import|return)\b")


def _split_segments(text: str) -> list[tuple[bool, list[str]]]:
    """Split into (is_code, lines) runs; fenced blocks are code."""
    segments: list[tuple[bool, list[str]]] = []
    current: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        if _FENCE.match(line):
            if not in_fence:
                if current:
                    segments.append((False, current))
                current, in_fence = [line], True
            else:
                current.append(line)
                segments.append((True, current))
                current, in_fence = [], False
            continue
        current.append(line)
    if current:
        segments.append((in_fence, current))  # unterminated fence stays protected
    return segments


def _is_code_line(line: str) -> bool:
    return line.startswith(("    ", "\t")) or bool(_CODE_HINT.search(line))


def _edit_prose(line: str, edit: Callable[[str], str]) -> str:
    """Apply ``edit`` outside inline `code` spans."""
    parts = re.split(r"(`[^`]*`)", line)
    return "".join(part if part.startswith("`") else edit(part) for part in parts)


def _normalized(text: str) -> str:
    return " ".join(text.casefold().split())


# --------------------------------------------------------------------------- rules


def _whitespace(lines: list[str], result: CompressionResult) -> list[str]:
    out: list[str] = []
    blank_run = 0
    for line in lines:
        new = line.rstrip()
        if new and not _is_code_line(new):
            indent = len(new) - len(new.lstrip(" "))
            new = new[:indent] + _edit_prose(
                new[indent:], lambda part: re.sub(r"[ \t]{2,}", " ", part)
            )
        if not new:
            blank_run += 1
            if blank_run > 1:
                result.changes["whitespace"] += 1
                continue
        else:
            blank_run = 0
        if new != line:
            result.changes["whitespace"] += 1
        out.append(new)
    return out


def _adjacent_duplicates(lines: list[str], result: CompressionResult) -> list[str]:
    out: list[str] = []
    for line in lines:
        if line.strip() and out and line == out[-1]:
            result.changes["adjacent_duplicate_lines"] += 1
            result.removed_lines += 1
            continue
        out.append(line)
    return out


def _repeated_lines(lines: list[str], seen: set[str], result: CompressionResult) -> list[str]:
    out: list[str] = []
    for line in lines:
        key = _normalized(line)
        if key and len(tokenize(line)) >= MIN_DEDUP_WORDS and not _is_code_line(line):
            if key in seen:
                result.changes["repeated_lines"] += 1
                result.removed_lines += 1
                continue
            seen.add(key)
        out.append(line)
    return out


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


def _repeated_sentences(lines: list[str], seen: set[str], result: CompressionResult) -> list[str]:
    out: list[str] = []
    for line in lines:
        if _is_code_line(line) or "`" in line:
            out.append(line)
            continue
        sentences = _SENTENCE_SPLIT.split(line)
        kept = []
        for sentence in sentences:
            key = _normalized(sentence)
            if len(tokenize(sentence)) >= MIN_DEDUP_WORDS and key in seen:
                result.changes["repeated_sentences"] += 1
                continue
            if len(tokenize(sentence)) >= MIN_DEDUP_WORDS:
                seen.add(key)
            kept.append(sentence)
        new = " ".join(kept)
        if line.strip() and not new.strip():
            result.removed_lines += 1
            continue
        out.append(new)
    return out


# Politeness and hedging that carry no instruction. Matched case-insensitively at
# word boundaries; the next word is re-capitalized when a sentence start is removed.
_FILLERS = [
    r"^(?:hello|hi|hey|hai|helo|salam|assalamualaikum)(?: there| semua)?[!,.]",
    r"i would (?:really )?appreciate it if you could",
    r"it would be (?:great|helpful|nice) if you could",
    r"i (?:would like|want|need) you to",
    r"i would like to ask you to",
    r"please",
    r"kindly",
    r"basically,?",
    r"feel free to",
    r"thank you(?: (?:so|very) much)?(?: in advance)?[.!]?",
    r"thanks(?: in advance)?[.!]?",
    # Bahasa Melayu. "kalau boleh" (if possible) is kept: removing it would turn an
    # optional request into a requirement. "minta" is kept: often content (minta maaf).
    r"sila",
    r"saya (?:nak|mahu|ingin|hendak) (?:anda|awak|kamu|korang) (?:untuk )?",
    r"saya harap (?:anda|awak|kamu) (?:boleh|dapat) ",
    (
        r"terima kasih(?: (?:banyak|banyak-banyak|sangat))?(?: (?:ya|ye))?"
        r"(?: (?:terlebih dahulu|awal-awal))?[.!]?"
    ),
]
_FILLER_RE = re.compile(r"\b(?:" + "|".join(_FILLERS) + r")\s*", re.IGNORECASE)
# Only at a sentence start: "Could you explain X?" -> "Explain X?", but never
# "What would you recommend?".
_LEADING_ASK_RE = re.compile(
    r"(^|[.!?]\s+)(?:"
    r"(?:could|can|would|will) you (?:please |kindly )?"
    # Malay: "Boleh anda/awak...", "Boleh tak awak tolong...", "Tolong...", "Mohon...".
    # A bare "Boleh ...?" is kept: it may mean "Can I ...?".
    r"|boleh(?:kah)? (?:tak |tidak )?(?:anda|awak|kamu|korang) (?:tolong )?"
    r"|boleh (?:tak )?tolong "
    r"|tolong "
    r"|mohon "
    r")(?=\w)",
    re.IGNORECASE,
)

# Wordy phrase -> concise equivalent with the same meaning.
_WORDY = {
    "in order to": "to",
    "due to the fact that": "because",
    "owing to the fact that": "because",
    "in spite of the fact that": "although",
    "despite the fact that": "although",
    "at this point in time": "now",
    "at the present time": "now",
    "in the event that": "if",
    "for the purpose of": "for",
    "with regard to": "about",
    "with respect to": "about",
    "in regard to": "about",
    "a large number of": "many",
    "a majority of": "most",
    "in the near future": "soon",
    "is able to": "can",
    "are able to": "can",
    "has the ability to": "can",
    "make sure that": "ensure",
    "it is important to note that": "note:",
    "please note that": "note:",
    "as well as": "and",
    "in addition to": "besides",
    "prior to": "before",
    "subsequent to": "after",
    "each and every": "every",
    "first and foremost": "first",
    # Bahasa Melayu
    "dalam usaha untuk": "untuk",
    "bagi tujuan untuk": "untuk",
    "bagi tujuan": "untuk",
    "disebabkan oleh fakta bahawa": "kerana",
    "oleh kerana": "kerana",
    "pada masa ini": "kini",
    "pada masa sekarang": "kini",
    "sekiranya": "jika",
    "seandainya": "jika",
    "adalah penting untuk diambil perhatian bahawa": "nota:",
    "ambil perhatian bahawa": "nota:",
    "pastikan bahawa": "pastikan",
    "dan juga": "dan",
    "serta juga": "serta",
    "sebelum daripada": "sebelum",
    "selepas daripada": "selepas",
    "mampu untuk": "mampu",
    "dengan secepat mungkin": "secepat mungkin",
}
_WORDY_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(_WORDY, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def _match_case(original: str, replacement: str) -> str:
    return replacement[:1].upper() + replacement[1:] if original[:1].isupper() else replacement


def _tidy_prose(body: str) -> str:
    """Clean up after removals, on a whole line body, never inside `code` spans.

    Only the first prose piece is at the start of the line; later pieces follow a
    code span, so their leading spaces are meaningful and must be kept.
    """
    parts = re.split(r"(`[^`]*`)", body)
    for index, part in enumerate(parts):
        if part.startswith("`"):
            continue
        part = re.sub(r"(?<=[.!?])\s+(?=[.!?]|$)", "", part)  # space before nothing
        part = re.sub(r"[ \t]+([,.!?])", r"\1", part)  # space before punctuation
        part = re.sub(r"[ \t]{2,}", " ", part)
        part = re.sub(r"([.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), part)
        if index == 0:
            part = re.sub(r"^[,\s]+", "", part)
            part = part[:1].upper() + part[1:]
        parts[index] = part
    return "".join(parts).rstrip()


def _phrases(lines: list[str], result: CompressionResult) -> list[str]:
    def fillers(text: str) -> str:
        def drop(match: re.Match) -> str:
            result.changes["filler_phrases"] += 1
            return ""

        new = _LEADING_ASK_RE.sub(lambda m: (drop(m), m.group(1))[1], text)
        return _FILLER_RE.sub(drop, new)

    def wordy(text: str) -> str:
        def swap(match: re.Match) -> str:
            result.changes["wordy_phrases"] += 1
            phrase = match.group(1)
            return _match_case(phrase, _WORDY[phrase.lower()])

        return _WORDY_RE.sub(swap, text)

    out: list[str] = []
    for line in lines:
        if not line.strip() or _is_code_line(line):
            out.append(line)
            continue
        indent = line[: len(line) - len(line.lstrip())]
        prefix_match = re.match(r"^(\s*(?:[-*+]|\d+[.)]|#{1,6})\s+)", line)
        prefix = prefix_match.group(1) if prefix_match else indent
        body = line[len(prefix) :]
        new_body = _edit_prose(body, lambda part: wordy(fillers(part)))
        if new_body != body:
            new_body = _tidy_prose(new_body)
        if body.strip() and not new_body.strip():
            result.removed_lines += 1  # the line was only filler ("Thank you!")
            continue
        out.append(prefix + new_body)
    return out


def _near_duplicates(lines: list[str], result: CompressionResult) -> list[str]:
    out: list[str] = []
    previous: list[str] = []
    for line in lines:
        words = set(tokenize(line))
        if len(words) >= MIN_DEDUP_WORDS and not _is_code_line(line):
            for earlier in previous:
                if (
                    words <= set(tokenize(earlier))
                    and jaccard_similarity(line, earlier) >= 0.6
                    and not negation_mismatch(line, earlier)
                ):
                    result.changes["near_duplicate_lines"] += 1
                    result.removed_lines += 1
                    break
            else:
                previous.append(line)
                out.append(line)
            continue
        out.append(line)
    return out


_EMPHASIS = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")


def _markdown_emphasis(lines: list[str], result: CompressionResult) -> list[str]:
    def strip(text: str) -> str:
        new, count = _EMPHASIS.subn(r"\2", text)
        result.changes["markdown_emphasis"] += count
        return new

    return [line if _is_code_line(line) else _edit_prose(line, strip) for line in lines]


# --------------------------------------------------------------------------- pipeline


def compress(text: str, level: Level = "balanced") -> CompressionResult:
    """Compress prose while leaving code untouched. Returns text and applied changes."""
    if level not in LEVELS:
        raise ValueError(f"Unknown compression level: {level}")

    result = CompressionResult(text=text)
    seen_lines: set[str] = set()
    seen_sentences: set[str] = set()
    output: list[str] = []

    for is_code, lines in _split_segments(text.replace("\r\n", "\n")):
        if is_code:
            output.extend(lines)
            continue
        lines = _whitespace(lines, result)
        lines = _adjacent_duplicates(lines, result)
        if level in ("balanced", "aggressive"):
            lines = _repeated_lines(lines, seen_lines, result)
            lines = _phrases(lines, result)
            lines = _repeated_sentences(lines, seen_sentences, result)
        if level == "aggressive":
            lines = _near_duplicates(lines, result)
            lines = _markdown_emphasis(lines, result)
        output.extend(lines)

    compressed = "\n".join(output).strip("\n")
    if compressed != text and compressed == text.replace("\r\n", "\n").strip("\n"):
        result.changes["whitespace"] += 1  # only leading/trailing blank lines changed
    result.text = compressed if compressed.strip() else text
    return result
