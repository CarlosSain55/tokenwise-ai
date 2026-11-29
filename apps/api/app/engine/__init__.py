"""HACO engine: pure, HTTP-independent prompt-optimization algorithms.

Modules
-------
compression    Rule-based compression pipeline (dedup, filler, near-duplicates); code protected.
deduplication  Conservative exact-line removal for plain prose.
jaccard        Lexical line similarity (word-set intersection over union).
semantic       Optional sentence-embedding cosine similarity (local fastembed model).
bm25           Okapi BM25 relevance ranking.
relevance      Sentence relevance to the prompt's instruction (BM25 + embeddings), with
               instruction/constraint protection. Advisory only.
brevity        Opt-in concise-answer instruction.
text           English / Bahasa Melayu tokenization, stopwords, stemming, negation check.
tokenizer      Exact token counting (tiktoken; Claude via Anthropic's API).
"""
