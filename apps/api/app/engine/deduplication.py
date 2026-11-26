"""Conservative deduplication for independently repeated prose lines."""

import re

# Don't modify code, JSON, XML/HTML or structured one-line prompts.
STRUCTURED_MARKERS = ("~~~", "```", "{", "}", "<", ">")
LIST_PREFIX = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s)")


def remove_duplicate_lines(prompt: str) -> tuple[str, int, list[str]]:
    """Remove repeated standalone lines while retaining order and exact remaining text.

    Safety decision: perform no transformation for code-like or structured input.
    This is a conservative heuristic; it cannot guarantee semantic equivalence.
    """
    lines = prompt.splitlines(keepends=True)
    warnings = ["Exact-line deduplication only; this does not verify semantic equivalence."]

    if len(lines) < 2 or any(marker in prompt for marker in STRUCTURED_MARKERS):
        return prompt, 0, warnings

    # Repeated list items can represent deliberate ordering or requirements.
    if any(LIST_PREFIX.match(line) or line.startswith(("    ", "\t")) for line in lines):
        warnings.append("Structured or indented content was left untouched to preserve structure.")
        return prompt, 0, warnings

    # Only remove duplicates among adjacent independent lines; separated
    # repetition can carry distinct emphasis or context.
    seen_last: str | None = None
    result: list[str] = []
    removed = 0

    for line in lines:
        content = line.rstrip("\r\n")
        if content.strip() and content == seen_last:
            removed += 1
            continue
        result.append(line)
        seen_last = content

    return "".join(result), removed, warnings
