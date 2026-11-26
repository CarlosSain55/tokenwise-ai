"""HACO engine: pure, HTTP-independent algorithms shared by every feature.

Modules
-------
tokenizer      Exact GPT token counting (tiktoken) and the supported-model list.
deduplication  Conservative adjacent exact-line removal.
jaccard        Lexical line-similarity detection (advisory only).
bm25           Query-aware lexical relevance ranking.
token_budget   Budgeted context selection with mandatory-block protection.
composer       Deterministic prompt assembly for fair token comparisons.
quality        Lexical coverage diagnostics for a context selection.
"""
