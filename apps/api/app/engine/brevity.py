"""Opt-in "concise answer" instruction.

Answers usually cost far more tokens than prompts (and output tokens are priced higher),
so asking for a concise answer often saves more than compressing the prompt itself.
The instruction is skipped when the prompt already sets a length or format, so it
never overrides what the user asked for.
"""

import re

# Chosen by measurement (scripts/run_concise_experiment.ps1, docs section 17): on 20
# prompts, answers were 60% shorter with 0 regressions. A longer wording ("Answer
# concisely: no preamble, no repetition, only what was asked.") saved slightly more
# but caused a regression and costs ~4x the prompt tokens.
CONCISE_INSTRUCTION = "Be concise."

# The prompt already controls length/format: don't add a competing instruction.
_EXISTING_LENGTH_RULE = re.compile(
    # Explicit brevity/detail requests about the answer itself. A bare "short" or
    # "brief" ("a short story", "a brief history") describes content, not answer length.
    r"\b(concise(ly)?|succinct(ly)?|briefly|in detail|detailed|thorough(ly)?|"
    r"(be|keep it|keep (it|the answer|your answer|the response|your response))\s+"
    r"(short|brief|concise)|"
    r"(short|brief|one-line|one line)\s+(answer|response|reply)|"
    r"(under|at most|no more than|max(imum)?|up to|exactly|only|in)\s+"
    r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|a few)\s*"
    r"(words?|sentences?|lines?|paragraphs?|bullets?|bullet points?|items?|steps?|rows?)|"
    r"one (word|sentence|line|paragraph)|"
    r"only\s+['\"]?(yes|no)|answer with only|reply with only|respond with only)\b",
    re.IGNORECASE,
)


def has_length_rule(text: str) -> bool:
    return bool(_EXISTING_LENGTH_RULE.search(text))


def add_concise_instruction(text: str, instruction: str | None = None) -> tuple[str, bool]:
    """Append the instruction on its own line. Returns (text, added)."""
    if not text.strip() or has_length_rule(text):
        return text, False
    return f"{text.rstrip()}\n\n{instruction or CONCISE_INSTRUCTION}", True
