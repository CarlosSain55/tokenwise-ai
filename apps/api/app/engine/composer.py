"""Compose consistent prompts for accurate token comparisons."""


def compose_prompt(query: str, contexts: list[str]) -> str:
    """Create a reusable prompt without altering user wording."""
    query_section = f"USER QUERY:\n{query}"

    if not contexts:
        return query_section

    context_section = "\n\n".join(contexts)

    return f"{query_section}\n\nRELEVANT CONTEXT:\n{context_section}"
