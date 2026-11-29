# Algorithm test report

Generated 2026-11-29 14:28 UTC · tokenizer `gpt-4o-mini` · embeddings on

**23/23 cases passed**, 0 failed, 0 skipped · 118/118 checks passed

| Technique | Cases | Passed | Failed | Skipped |
|---|---|---|---|---|
| Rule-based deduplication | 8 | 8 | 0 | 0 |
| Jaccard similarity | 3 | 3 | 0 | 0 |
| Sentence-embedding cosine similarity | 2 | 2 | 0 | 0 |
| BM25 relevance | 4 | 4 | 0 | 0 |
| Constraint validation | 6 | 6 | 0 | 0 |

**BM25 off-topic flagging:** precision 100.0%, recall 100.0% (TP 3, FP 0, FN 0, TN 6)

**Tokens:** 490 -> 437 across all cases; average reduction 24.94% where tokens were saved

## Cases

### PASS · dedup-adjacent-line (Rule-based deduplication, safe)

Adjacent duplicate line is removed (safe level)

Tokens 17 -> 13 (23.53% saved) · 255.2 ms

- [x] tokens never increase — 17 -> 13
- [x] output not empty
- [x] keeps 'Write a Python function that sorts a list.'
- [x] 'Use type hints.' appears 1x — found 1x
- [x] rule adjacent_duplicate_lines applied — applied: ['adjacent_duplicate_lines']

### PASS · dedup-repeated-line (Rule-based deduplication, balanced)

A line repeated later in the prompt is removed

Tokens 27 -> 20 (25.93% saved) · 12.9 ms

- [x] tokens never increase — 27 -> 20
- [x] output not empty
- [x] keeps 'Mention the moon once.'
- [x] 'Keep the tone calm and hopeful.' appears 1x — found 1x
- [x] rule repeated_lines applied — applied: ['repeated_lines']

### PASS · dedup-repeated-sentence (Rule-based deduplication, balanced)

A sentence repeated inside a paragraph is removed

Tokens 36 -> 30 (16.67% saved) · 18.6 ms

- [x] tokens never increase — 36 -> 30
- [x] output not empty
- [x] keeps 'Dana owns the release checklist.'
- [x] 'Focus on decisions and owners.' appears 1x — found 1x
- [x] rule repeated_sentences applied — applied: ['repeated_sentences']

### PASS · dedup-filler (Rule-based deduplication, balanced)

Politeness and filler phrases are removed, the task is kept

Tokens 29 -> 12 (58.62% saved) · 6.0 ms

- [x] tokens never increase — 29 -> 12
- [x] output not empty
- [x] keeps 'database index'
- [x] keeps 'simple example'
- [x] removes 'Hello'
- [x] removes 'please'
- [x] removes 'Basically'
- [x] removes 'Thank you'
- [x] rule filler_phrases applied — applied: ['filler_phrases']
- [x] saves >= 30% tokens — saved 58.62%

### PASS · dedup-wordy (Rule-based deduplication, balanced)

Wordy phrases are replaced by shorter equivalents

Tokens 26 -> 20 (23.08% saved) · 6.5 ms

- [x] tokens never increase — 26 -> 20
- [x] output not empty
- [x] keeps 'To pass the audit'
- [x] keeps 'Because the deadline is close'
- [x] removes 'In order to'
- [x] removes 'Due to the fact that'
- [x] rule wordy_phrases applied — applied: ['wordy_phrases']

### PASS · dedup-whitespace (Rule-based deduplication, safe)

Repeated spaces and extra blank lines are trimmed

Tokens 17 -> 15 (11.76% saved) · 11.9 ms

- [x] tokens never increase — 17 -> 15
- [x] output not empty
- [x] keeps 'Good morning, everyone.'
- [x] keeps 'Keep it formal.'
- [x] removes '   '
- [x] removes '\n\n\n'
- [x] rule whitespace applied — applied: ['whitespace']

### PASS · dedup-safe-keeps-filler (Rule-based deduplication, safe)

Safe level does not touch wording

Tokens 10 -> 10 (0.0% saved) · 5.5 ms

- [x] tokens never increase — 10 -> 10
- [x] output not empty
- [x] prompt left unchanged

### PASS · dedup-structure-kept (Rule-based deduplication, balanced)

Short structural labels that repeat are kept

Tokens 25 -> 25 (0.0% saved) · 13.2 ms

- [x] tokens never increase — 25 -> 25
- [x] output not empty
- [x] 'Example:' appears 2x — found 2x

### PASS · jaccard-near-duplicate (Jaccard similarity, aggressive)

Near-duplicate line (word subset, Jaccard >= 0.6) is removed at aggressive level

Tokens 20 -> 14 (30.0% saved) · 5.7 ms

- [x] tokens never increase — 20 -> 14
- [x] output not empty
- [x] keeps 'Write the answer in plain English.'
- [x] keeps 'List three risks of the plan.'
- [x] removes 'Write the answer in English.'
- [x] rule near_duplicate_lines applied — applied: ['near_duplicate_lines']

### PASS · jaccard-negation-guard (Jaccard similarity, aggressive)

Lines with opposite meaning are never merged, even when similar

Tokens 16 -> 16 (0.0% saved) · 11.5 ms

- [x] tokens never increase — 16 -> 16
- [x] output not empty
- [x] prompt left unchanged
- [x] rule near_duplicate_lines not applied

### PASS · jaccard-hint-only (Jaccard similarity, balanced)

Very similar lines are reported as a hint at balanced level, not removed

Tokens 21 -> 21 (0.0% saved) · 7.8 ms

- [x] tokens never increase — 21 -> 21
- [x] output not empty
- [x] keeps 'Summarize the report in three bullet points.'
- [x] keeps 'Summarize the report in three short bullet points.'
- [x] lexical hint for lines 1-2 — score 0.875, opposite risk False

### PASS · embedding-paraphrase-hint (Sentence-embedding cosine similarity, balanced)

Paraphrased lines with no word overlap are found by meaning

Tokens 12 -> 12 (0.0% saved) · 10.1 ms

- [x] tokens never increase — 12 -> 12
- [x] output not empty
- [x] keeps 'Write the answer in English.'
- [x] keeps 'Respond using the English language.'
- [x] semantic hint for lines 1-2 — score 0.883, opposite risk False

### PASS · embedding-opposite-meaning (Sentence-embedding cosine similarity, aggressive)

Embeddings rate opposite rules as similar; the negation check flags the risk

Tokens 10 -> 10 (0.0% saved) · 5.5 ms

- [x] tokens never increase — 10 -> 10
- [x] output not empty
- [x] prompt left unchanged
- [x] semantic hint for lines 1-2 (opposite meaning flagged) — score 0.9145, opposite risk True

### PASS · bm25-off-topic (BM25 relevance, balanced)

Off-topic sentence is flagged; instruction and rule are protected

Tokens 35 -> 35 (0.0% saved) · 18.4 ms

- [x] tokens never increase — 35 -> 35
- [x] output not empty
- [x] keeps 'Milo'
- [x] flags 'my cat is called Milo' as off-topic — role: low_relevance
- [x] does not flag 'Explain how Python decorators work' — role: instruction
- [x] does not flag 'Keep the answer under 150 words.' — role: constraint
- [x] 'Explain how Python decorators work' is instruction — role: instruction
- [x] 'Keep the answer under 150 words.' is constraint — role: constraint

### PASS · bm25-context-related (BM25 relevance, balanced)

Background data that shares words with the task is not flagged

Tokens 42 -> 42 (0.0% saved) · 21.1 ms

- [x] tokens never increase — 42 -> 42
- [x] output not empty
- [x] flags 'My favourite football team' as off-topic — role: low_relevance
- [x] does not flag 'The customers table has id and name.' — role: related
- [x] does not flag 'The orders table has customer_id' — role: related

### PASS · bm25-continues-topic (BM25 relevance, balanced)

A sentence continuing a related paragraph is kept as related

Tokens 35 -> 35 (0.0% saved) · 17.8 ms

- [x] tokens never increase — 35 -> 35
- [x] output not empty
- [x] does not flag 'Article: Remote work has grown' — role: related
- [x] does not flag 'Many companies now offer hybrid schedules' — role: related

### PASS · bm25-question-instruction (BM25 relevance, balanced)

A question is detected as the instruction; an unrelated aside is flagged

Tokens 18 -> 18 (0.0% saved) · 12.4 ms

- [x] tokens never increase — 18 -> 18
- [x] output not empty
- [x] flags 'I just bought a new bicycle' as off-topic — role: low_relevance
- [x] 'What are the main causes of inflation?' is instruction — role: instruction

### PASS · constraint-code-block (Constraint validation, aggressive)

Fenced code is never modified, even with duplicates and filler inside

Tokens 29 -> 24 (17.24% saved) · 5.3 ms

- [x] tokens never increase — 29 -> 24
- [x] output not empty
- [x] code blocks unchanged — 1/1 blocks identical
- [x] keeps "```python\n# please keep this comment\nprint('hi')\nprint('hi')\n```"
- [x] removes 'Thank you'

### PASS · constraint-inline-code (Constraint validation, aggressive)

Inline code spans are never modified

Tokens 17 -> 14 (17.65% saved) · 0.2 ms

- [x] tokens never increase — 17 -> 14
- [x] output not empty
- [x] keeps '`please_wait()`'
- [x] keeps '`wait()`'
- [x] keeps 'to simplify the API'
- [x] removes 'in order to'

### PASS · constraint-no-token-increase (Constraint validation, aggressive)

A prompt with nothing to remove is returned unchanged

Tokens 13 -> 13 (0.0% saved) · 0.1 ms

- [x] tokens never increase — 13 -> 13
- [x] output not empty
- [x] prompt left unchanged

### PASS · constraint-negation-kept (Constraint validation, aggressive)

Rules with negation survive every level

Tokens 21 -> 21 (0.0% saved) · 7.6 ms

- [x] tokens never increase — 21 -> 21
- [x] output not empty
- [x] keeps 'Do not mention the price.'
- [x] keeps 'Never use exclamation marks.'
- [x] 'Do not mention the price.' is constraint — role: constraint
- [x] 'Never use exclamation marks.' is constraint — role: constraint

### PASS · constraint-concise-skipped (Constraint validation, balanced)

Concise line is not added when the prompt already sets a length

Tokens 8 -> 8 (0.0% saved) · 0.1 ms

- [x] tokens never increase — 8 -> 8
- [x] output not empty
- [x] removes 'Be concise.'
- [x] rule concise_instruction not applied

### PASS · constraint-concise-added (Constraint validation, balanced)

Concise line is added when the prompt sets no length

Tokens 6 -> 9 (-50.0% saved) · 6.0 ms

- [x] tokens never increase — 6 -> 6
- [x] output not empty
- [x] keeps 'Be concise.'
- [x] rule concise_instruction applied — applied: ['concise_instruction']
