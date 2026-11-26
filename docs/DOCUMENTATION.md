# TokenWise AI — Full Documentation

**Version 0.2.0** · Less noise. More signal.

TokenWise measures and reduces the number of tokens in prompts sent to large language
models (LLMs). It has two tools:

- **Prompt Optimizer**: compresses a prompt (filler, repeats, wordiness) and reports
  exactly how many tokens were saved. Code is never modified.
- **Context Selection**: given a question and many blocks of reference text, picks the
  most relevant blocks that fit a token budget, always keeping blocks marked as mandatory.

It runs locally, needs no API keys for its core features, and never stores prompt text on
the server.

---

## Contents

1. [Quick start](#1-quick-start)
2. [Using the app](#2-using-the-app)
3. [System architecture](#3-system-architecture)
4. [Project structure](#4-project-structure)
5. [Algorithms](#5-algorithms)
6. [API reference](#6-api-reference)
7. [Configuration](#7-configuration)
8. [Frontend](#8-frontend)
9. [Data, privacy and security](#9-data-privacy-and-security)
10. [Testing and quality checks](#10-testing-and-quality-checks)
11. [Deployment](#11-deployment)
12. [Extending TokenWise](#12-extending-tokenwise)
13. [Troubleshooting](#13-troubleshooting)
14. [Known limitations](#14-known-limitations)
15. [Glossary](#15-glossary)

---

## 1. Quick start

### Requirements

| Tool | Version |
|---|---|
| Node.js | 20.9 or newer (npm included) |
| Python | 3.11 or newer |
| OS | Windows, macOS or Linux (commands below are PowerShell) |

### First-time setup

```powershell
# Frontend (repository root)
npm install
Copy-Item apps/web/.env.example apps/web/.env.local

# Backend
cd apps/api
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,all]"   # ".[dev]" = minimal install
Copy-Item .env.example .env
```

### Run (two terminals)

```powershell
# Terminal 1: API
cd apps/api
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

```powershell
# Terminal 2: website (repository root)
npm run dev
```

| URL | What |
|---|---|
| http://localhost:3000 | Website |
| http://localhost:3000/optimizer | Prompt Optimizer |
| http://127.0.0.1:8000/docs | Interactive API documentation (Swagger) |
| http://127.0.0.1:8000/api/v1/health | Health check |

### Optional extras

Installed with `pip install -e ".[extra]"`:

| Extra | Enables | Notes |
|---|---|---|
| `claude` | Exact Claude token counts | Also set `ANTHROPIC_API_KEY`. Measured text is sent to Anthropic. |
| `semantic` | Meaning-based ranking and similarity | Downloads a ~70 MB model on first use, then runs offline. |
| `redis` | Rate limits shared across servers | Set `RATE_LIMIT_BACKEND=redis` and `REDIS_URL`. |
| `all` | All three above | |

---

## 2. Using the app

### 2.1 Prompt Optimizer (`/optimizer`)

1. Paste a prompt (or click **Load sample**).
2. Choose a **Model**, which decides the tokenizer used for counting.
3. Choose a **Level**:
   - **Safe**: whitespace and immediately repeated lines only.
   - **Balanced** (default): also repeated lines/sentences anywhere, filler and wordy phrases.
   - **Aggressive**: also near-duplicate lines and `**bold**` markers.
4. Click **Analyze & optimize** (or press **Ctrl + Enter**).

The results show:

| Panel | Content |
|---|---|
| Optimized prompt | The compressed text, with a copy button |
| Optimization results | Input tokens, optimized tokens, tokens saved, % reduction |
| What changed | Each rule that fired and how many times |
| Similar lines to review | Pairs of lines that look redundant (advisory; nothing removed). Pairs where one line negates the other are flagged as possible opposite meanings. |

Tick **Save prompt text for this run** to keep the original and optimized text in this
browser's history. Otherwise only token counts are saved.

**Example (Balanced):**

```text
Before (66 tokens)
Hello! Could you please help me write a Python function that sorts a list?
I would like you to make sure that the function is efficient.   Please use type hints.

In order to test it, please write a few unit tests as well as a short explanation.
Please use type hints.
Thank you so much in advance!

After (35 tokens, −47%)
Help me write a Python function that sorts a list?
Ensure the function is efficient. Use type hints.

To test it, write a few unit tests and a short explanation.
```

### 2.2 Context Selection (`/context`)

1. Enter the **User query** (the question you will ask the LLM).
2. Paste **Context blocks**, separated by a line containing only `---`.
3. Optionally tick blocks under **Mandatory context protection**; these are always kept.
4. Set the **Token budget** (maximum tokens for the selected context, 1–8192).
5. Choose **Model** and **Relevance ranking**:
   - **Auto**: meaning + words if the server has the `semantic` extra, otherwise words.
   - **Shared words only (BM25)**.
   - **Meaning + words** (hybrid).
6. Click **Select relevant context**.

Results:

| Panel | Content |
|---|---|
| Context Savings | Tokens of all blocks vs. selected blocks |
| Quality Diagnostics | Query-term coverage, missing terms, relevant blocks that were excluded |
| Selected & Excluded Blocks | Each block with its word score and (hybrid) meaning score |
| Final Optimized Prompt | `USER QUERY + RELEVANT CONTEXT`, ready to copy, with its token count |

### 2.3 Dashboard (`/dashboard`) and History (`/history`)

- **Dashboard**:
  - Totals and a savings chart for your last 20 runs in this browser.
  - **All users on this server**: anonymous totals from the API database.
- **History**:
  - Search, filter by model, and sort past runs.
  - Runs saved with text can be expanded and reused with **Reuse optimized prompt**.

### 2.4 Theme

Use the **Dark / Light** button in the dashboard top bar. The choice is remembered and
applied before the page paints. Without a saved choice, the OS setting is used.

---

## 3. System architecture

```
┌──────────────────────────── Browser ────────────────────────────┐
│  Next.js pages: /  /dashboard  /optimizer  /context  /history   │
│      │ fetch JSON                         ▲ localStorage        │
│      │                                    │ (history, theme)    │
└──────┼────────────────────────────────────┴─────────────────────┘
       │  /api/v1/*
       ▼
┌──────────────────────────── FastAPI ────────────────────────────┐
│  Middleware:  CORS  →  Rate limit  →  Request-size limit        │
│                                                                 │
│  api/router.py (/api/v1)                                        │
│   ├─ /health  /models  /stats                                   │
│   ├─ features/optimization   router → service → schemas         │
│   └─ features/context        router → service → schemas         │
│                     │                         │                 │
│                     ▼                         ▼                 │
│  engine/  (pure algorithms)          db/  (anonymous metrics)   │
│   compression, tokenizer, bm25,       analysis_runs table       │
│   ranking, token_budget, quality…                               │
└───────┬───────────────────────┬─────────────────────────────────┘
        │ optional              │ optional
        ▼                       ▼
  Anthropic count_tokens    Redis (shared rate limit)
  (Claude models only)
```

### Layering rules

| Layer | Responsibility | May import |
|---|---|---|
| `features/*/router.py` | HTTP: status codes, dependencies, metrics recording | service, schemas, db |
| `features/*/service.py` | One use case end-to-end | engine, schemas |
| `features/*/schemas.py` | Request/response validation (Pydantic) | engine (types only) |
| `engine/*` | Algorithms. **No** FastAPI, **no** database | other engine modules |
| `db/*` | SQLAlchemy models and metric queries | core |

Frontend rules:
- `app/` pages only combine a layout with a feature component.
- Features may import shared code (`components/`, `hooks/`, `lib/`).
- Shared code never imports features.

### Request lifecycle (Optimizer)

```
User clicks "Analyze & optimize"
 → OptimizerWorkspace.handleOptimize()
 → features/optimizer/api.ts → lib/api.ts postJson()
 → POST /api/v1/optimization/analyze
     CORS ✓ → rate limit ✓ → size limit ✓ → Pydantic validation ✓
     → optimization/service.analyze_prompt()
         → engine.tokenizer.count_tokens()      (original)
         → engine.compression.compress()        (candidate)
         → engine.tokenizer.count_tokens()      (candidate)
         → keep candidate only if fewer tokens
         → engine.jaccard / engine.semantic     (similarity hints)
     → db.metrics.record_run()                  (token counts only)
 ← JSON response
 → render results; history/storage.saveHistory() (localStorage)
```

---

## 4. Project structure

```
tokenwise-ai/
├── package.json                npm workspaces root (dev, build, lint, typecheck, format)
├── README.md                   short setup guide
├── docs/
│   ├── DOCUMENTATION.md        this file
│   ├── architecture.md         architecture summary
│   └── coding-standards.md     conventions
├── .archive/                   old pre-refactor backups (git-ignored, safe to delete)
└── apps/
    ├── api/                    ── BACKEND (Python) ──
    │   ├── pyproject.toml      dependencies, extras, pytest + ruff config
    │   ├── requirements.txt    runtime deps for serverless hosts (Vercel)
    │   ├── index.py            Vercel entry point (re-exports app.main:app)
    │   ├── .env.example        configuration template
    │   ├── app/
    │   │   ├── main.py                 create_app(): middleware, handlers, routers
    │   │   ├── core/config.py          Settings (all environment variables)
    │   │   ├── api/
    │   │   │   ├── router.py           mounts everything under /api/v1
    │   │   │   └── routes/             health.py, models.py, stats.py
    │   │   ├── features/
    │   │   │   ├── validation.py       shared model-id validation
    │   │   │   ├── optimization/       router.py, service.py, schemas.py
    │   │   │   └── context/            router.py, service.py, schemas.py
    │   │   ├── engine/
    │   │   │   ├── models.py           model registry (single source of truth)
    │   │   │   ├── tokenizer.py        count_tokens(), count_many(), percentage()
    │   │   │   ├── claude_tokens.py    Anthropic count_tokens client + cache
    │   │   │   ├── compression.py      safe / balanced / aggressive pipeline
    │   │   │   ├── deduplication.py    legacy adjacent-duplicate helper
    │   │   │   ├── text.py             tokenize, stopwords, stemming, negation
    │   │   │   ├── jaccard.py          line similarity
    │   │   │   ├── semantic.py         optional embeddings (fastembed)
    │   │   │   ├── bm25.py             BM25 ranking
    │   │   │   ├── ranking.py          lexical or hybrid ranking
    │   │   │   ├── token_budget.py     budgeted selection
    │   │   │   ├── composer.py         final prompt format
    │   │   │   └── quality.py          coverage diagnostics
    │   │   ├── middleware/
    │   │   │   ├── rate_limit.py       memory / Redis stores
    │   │   │   └── request_size.py     body size cap
    │   │   └── db/
    │   │       ├── base.py, session.py engine and sessions
    │   │       ├── models.py           AnalysisRun table
    │   │       └── metrics.py          record_run(), aggregate_stats()
    │   ├── tests/              pytest suite (127 tests)
    │   └── scripts/benchmark_haco.py   reproducible benchmark → reports/
    └── web/                    ── FRONTEND (TypeScript) ──
        └── src/
            ├── app/                    routes only
            │   ├── layout.tsx          <html>, metadata, theme script
            │   ├── globals.css         imports styles in order
            │   ├── (marketing)/page.tsx            /
            │   └── (dashboard)/{dashboard,optimizer,context,history}/page.tsx
            ├── features/
            │   ├── optimizer/  components/ (Workspace, Results, Changes, Similarity), api.ts, types.ts
            │   ├── context/    components/ (Workspace, Savings, Quality, Blocks, FinalPrompt), api.ts, types.ts
            │   ├── history/    components/ (ActivityOverview, HistoryTable, ServerStats), storage.ts, useHistory.ts, types.ts
            │   └── landing/    components/LandingPage.tsx
            ├── components/
            │   ├── layout/     DashboardShell, PageHeader, ThemeToggle, MarketingNavbar
            │   ├── ui/         Panel, Notice, MetricGrid, ProgressBar, ModelOptions
            │   └── brand/      Logo
            ├── hooks/useCopyToClipboard.ts
            ├── lib/            api.ts (fetch + errors), models.ts (capabilities), format.ts
            └── styles/         base, marketing, workspace, optimizer, components, dashboard, responsive
```

---

## 5. Algorithms

All algorithms are deterministic and rule-based or classic information retrieval. No LLM
generates or rewrites text. The only network calls are optional: Claude token counting
and the one-time embedding model download.

### 5.1 Token counting (`engine/tokenizer.py`, `engine/models.py`)

| Models | Method | Exact? | Offline? |
|---|---|---|---|
| gpt-4o-mini, gpt-4o, gpt-4.1, gpt-4.1-mini, gpt-5, o3, o4-mini | tiktoken BPE `o200k_base` | Yes | Yes |
| gpt-4, gpt-3.5-turbo | tiktoken BPE `cl100k_base` | Yes | Yes |
| claude-opus-5-5, claude-sonnet-5-5, claude-haiku-5-5, claude-fable-5-2 | Anthropic `messages.count_tokens` | Yes* | No |

\* The API counts a whole message. TokenWise subtracts the fixed message wrapper, which it
measures once per model (`count("a") − 1`), so the result describes the text itself.
Results are cached (4,096 entries), and empty text costs 0.

GitHub Copilot's GPT options use the same OpenAI tokenizers listed above.

### 5.2 Prompt compression (`engine/compression.py`)

**Step 1: segmentation.** The text is split into **prose** and **code** segments:

| Treated as code (never modified) | Detection |
|---|---|
| Fenced blocks | Lines between ```` ``` ```` or `~~~` fences (an unclosed fence protects to the end) |
| Inline code | Anything inside `` `backticks` `` |
| Code-like lines | Indented by 4 spaces or a tab, or ending in `{ } ;`, or containing `=>`, HTML/XML tags, or starting with `def`, `class`, `function`, `import`, `return` |

**Step 2: rules applied to prose, in order:**

| # | Rule | Level | Behaviour |
|---|---|---|---|
| 1 | `whitespace` | safe | Strip trailing spaces; collapse runs of spaces/tabs (not leading indentation); collapse 2+ blank lines to one; trim leading/trailing blank lines |
| 2 | `adjacent_duplicate_lines` | safe | Remove a non-blank line identical to the line directly above |
| 3 | `repeated_lines` | balanced | Remove a line of ≥ 3 words whose normalized form (lowercase, single spaces) appeared earlier |
| 4 | `filler_phrases` | balanced | Remove greetings at line start, "Could/Can/Would/Will you (please)" **only at a sentence start**, "I would like/want/need you to", "please", "kindly", "basically", "feel free to", "thank you / thanks (in advance)". Sentence starts are re-capitalized. A line that was *only* filler is removed. |
| 4 | `wordy_phrases` | balanced | 27 replacements with the same meaning, e.g. *in order to → to*, *due to the fact that → because*, *in the event that → if*, *make sure that → ensure*, *as well as → and*, *prior to → before* |
| 5 | `repeated_sentences` | balanced | Split lines into sentences; remove a sentence of ≥ 3 words seen before |
| 6 | `near_duplicate_lines` | aggressive | Remove a line (≥ 3 words) when **all** its words appear in an earlier line, Jaccard ≥ 0.6, **and** both lines have the same polarity (see 5.4) |
| 7 | `markdown_emphasis` | aggressive | `**text**` / `__text__` → `text` |

List markers (`-`, `*`, `1.`) and heading markers (`#`) are preserved when phrases are edited.

**Step 3: safety check (service).** Count tokens of the result. If it is **not strictly
smaller**, return the original unchanged and report no changes.

**Deliberately not done:** paraphrasing, summarizing, translating, removing "just"
(it can mean "only"), "literally" or "actually", or removing a question like
"What would you recommend?".

### 5.3 Jaccard similarity (`engine/jaccard.py`)

```
J(A, B) = |words(A) ∩ words(B)| / |words(A) ∪ words(B)|
```

- **Words:** lowercase `\w+` tokens.
- **Scope:** only the first 200 non-blank lines, so the pairwise comparison stays bounded.
- **Output:** pairs with J ≥ 0.75 (pairs identical apart from case are skipped) are reported
  as *shared words* hints. They are advisory only.

### 5.4 Text normalization (`engine/text.py`)

| Function | Purpose |
|---|---|
| `tokenize` | Lowercase word list (used by Jaccard) |
| `relevance_terms` | Tokenize → remove ~100 stopwords (articles, pronouns, auxiliaries and instruction verbs such as *explain, describe, write*) → light stemming |
| `stem` | Conservative suffix stripping: *libraries → library*, *functions → function*, *loops → loop*; words ≤ 3 letters and words ending in *-ss/-us/-is* are kept |
| `surface_forms` | Maps stems back to the user's original words for display |
| `negation_mismatch` | True when exactly one of two texts contains *not, no, never, don't, without, except, avoid, nor* |

### 5.5 Embeddings (`engine/semantic.py`, optional)

- **Model:** `BAAI/bge-small-en-v1.5` via fastembed (ONNX, CPU, offline after download).
- **Similarity:** each text becomes a unit vector; similarity is the dot product (cosine).

**Measured behaviour** of the default model:

| Pair | Cosine |
|---|---|
| "Explain Python async functions" ↔ "Python async functions use async and await…" | 0.87 |
| "Explain Python async functions" ↔ "Python event loops manage … coroutines" | 0.78 |
| "Explain Python async functions" ↔ "CSS controls the styling…" | 0.48 |
| "Write the answer in English." ↔ "Respond using the English language." | 0.88 |
| "Allow external libraries." ↔ "Do not allow external libraries." | **0.92** |

The last row is why embeddings are **never** used to delete text, and why every semantic
match is paired with the negation check.

If the package is missing, disabled, or fails to load, every feature falls back to the
lexical methods automatically.

### 5.6 BM25 ranking (`engine/bm25.py`)

Okapi BM25, the classic search-engine relevance formula, over `relevance_terms`:

```
score(D, Q) = Σ_{t ∈ Q}  IDF(t) · tf(t,D)·(k1 + 1) / ( tf(t,D) + k1·(1 − b + b·|D|/avgdl) )

IDF(t) = ln( 1 + (N − df(t) + 0.5) / (df(t) + 0.5) )
k1 = 1.5    b = 0.75
```

| Symbol | Meaning |
|---|---|
| `tf(t,D)` | How often term *t* appears in block *D* |
| `df(t)` | How many blocks contain *t* |
| `N` | Number of blocks (max 500) |
| `|D|`, `avgdl` | Block length and average block length (in terms) |

- **Relevance:** a block is relevant when its score is > 0.
- **Ordering:** by score, highest first; ties keep the original order.

### 5.7 Hybrid ranking (`engine/ranking.py`)

When embeddings are available and ranking is `auto` or `hybrid`:

```
lexical  = BM25 / max(BM25 across blocks)
semantic = max(0, (cosine − 0.5) / 0.5)
score    = 0.5 · lexical + 0.5 · semantic
relevant = BM25 > 0  OR  cosine ≥ SEMANTIC_RELEVANCE_THRESHOLD (default 0.62)
```

The response field `ranking_method` reports what was actually used (`lexical` or `hybrid`).
Requesting `hybrid` on a server without embeddings returns HTTP 422.

### 5.8 Budgeted selection (`engine/token_budget.py`)

A greedy knapsack with mandatory items:

1. Validate mandatory indices (unique, in range).
2. Count the mandatory blocks joined with `\n\n`. If they exceed the budget, return
   `budget_insufficient` (the API turns this into **HTTP 409**).
3. Rank all blocks (5.6 / 5.7).
4. **Candidates:** relevant blocks, in rank order, excluding mandatory blocks and exact
   duplicates of text already kept.
5. Add candidates while the budget holds:
   - **Local tokenizers (GPT):** after each addition, recount the *exact* combined text
     (in original block order) and keep the block only if it fits.
   - **Remote tokenizers (Claude):**
     1. Count each candidate once (8 parallel requests) and plan with
        `sum(block tokens) + 1 per separator`.
     2. Verify the plan with one exact count.
     3. If it is over budget, drop the lowest-ranked optional block and recount.
6. **Status:**
   - `selected`: something was chosen.
   - `no_fit`: relevant blocks exist but none fit.
   - `no_relevance`: nothing is relevant.

Selected blocks are always output in their **original order**, not rank order.

### 5.9 Prompt composition (`engine/composer.py`)

```text
USER QUERY:
{query}

RELEVANT CONTEXT:
{block}

{block}
```

The same format is used for the "all blocks" and "selected blocks" versions, so the
prompt-level savings are a fair comparison.

### 5.10 Quality diagnostics (`engine/quality.py`)

| Output | Definition |
|---|---|
| `query_term_coverage` | % of the query's relevance terms present in the selected text |
| `missing_query_terms` | Those absent, shown as the user typed them |
| `relevant_excluded_indices` | Excluded blocks the ranker marked relevant |
| `review_required` | True if any term is missing, any relevant block was excluded, or nothing was selected |

---

## 6. API reference

- **Base URL:** `http://127.0.0.1:8000/api/v1`
- **Format:** all bodies are JSON.
- **Interactive docs:** `/docs` (Swagger) and `/redoc`.

### 6.1 `GET /health`

```json
{ "status": "ok", "service": "tokenwise-api" }
```

### 6.2 `GET /models`

The server's capabilities. The web app builds its model menu from this.

```json
{
  "default_model": "gpt-4o-mini",
  "models": [
    { "id": "gpt-4o-mini", "label": "GPT-4o mini", "provider": "openai",
      "available": true, "counting": "local", "note": "" },
    { "id": "claude-opus-5-5", "label": "Claude Opus 5.5", "provider": "anthropic",
      "available": false, "counting": "remote",
      "note": "Unavailable: set ANTHROPIC_API_KEY on the API server." }
  ],
  "compression_levels": ["safe", "balanced", "aggressive"],
  "semantic_ranking": true
}
```

### 6.3 `POST /optimization/analyze`

**Request**

| Field | Type | Default | Rules |
|---|---|---|---|
| `prompt` | string | required | 1–100,000 characters, ≤ 256,000 UTF-8 bytes, not whitespace-only, no NUL character |
| `model` | string | `gpt-4o-mini` | An `id` from `/models` that is `available` |
| `level` | `safe` \| `balanced` \| `aggressive` | `balanced` | |

```json
{ "prompt": "Please explain Python.\nPlease explain Python.", "model": "gpt-4o", "level": "balanced" }
```

**Response**

| Field | Type | Meaning |
|---|---|---|
| `original_text`, `optimized_text` | string | Before and after |
| `original_tokens`, `optimized_tokens`, `saved_tokens` | int | Exact counts |
| `reduction_percentage` | float | `saved / original × 100`, 2 decimals |
| `removed_lines` | int | Lines removed entirely |
| `model`, `level`, `strategy` | string | e.g. `haco_compression_balanced` |
| `changes` | `{rule, description, count}[]` | Rules that fired (see 5.2) |
| `warnings` | string[] | Review reminders and explanations |
| `similarity_matches` | `{first_line, second_line, score, method, opposite_meaning_risk}[]` | Line numbers refer to `optimized_text`; `method` is `lexical` or `semantic` |

### 6.4 `POST /context/select`

**Request**

| Field | Type | Default | Rules |
|---|---|---|---|
| `query` | string | required | 1–10,000 characters, not blank |
| `contexts` | string[] | required | 1–500 non-blank blocks, ≤ 100,000 characters total |
| `token_budget` | int | required | 1–8192 |
| `model` | string | `gpt-4o-mini` | Available model id |
| `mandatory_indices` | int[] | `[]` | Unique, 0-based, in range |
| `ranking` | `auto` \| `lexical` \| `hybrid` | `auto` | |

**Response** (main fields)

| Field | Meaning |
|---|---|
| `selection_status` | `selected` \| `no_fit` \| `no_relevance` |
| `ranking_method` | `lexical` \| `hybrid` (what was actually used) |
| `original_context_tokens`, `optimized_context_tokens`, `saved_tokens`, `reduction_percentage`, `used_tokens` | Context-only measurements (the budget applies here) |
| `selected_text` | Selected blocks joined by blank lines |
| `optimized_prompt` | Final composed prompt (5.9) |
| `original_prompt_tokens`, `optimized_prompt_tokens`, `prompt_tokens_saved`, `prompt_reduction_percentage` | Full-prompt measurements |
| `selected_contexts`, `excluded_contexts` | `{index, text, bm25_score, semantic_score, score}[]` |
| `query_term_coverage`, `missing_query_terms`, `relevant_excluded_indices`, `review_required`, `quality_warnings` | Diagnostics (5.10) |
| `warnings` | General caveats |

### 6.5 `GET /stats`

Anonymous aggregates only. Individual runs are never returned.

```json
{
  "recording_enabled": true,
  "total_runs": 4,
  "total_input_tokens": 312,
  "total_saved_tokens": 55,
  "average_reduction_percentage": 31.1,
  "by_feature": [{ "name": "optimizer", "runs": 3, "saved_tokens": 41 }],
  "by_model":   [{ "name": "gpt-4o-mini", "runs": 4, "saved_tokens": 55 }]
}
```

### 6.6 Errors

| Status | When | Body |
|---|---|---|
| 400 | Invalid `Content-Length` header | `{"detail": "Invalid Content-Length"}` |
| 409 | Mandatory blocks exceed the budget | `{"detail": {"code": "MANDATORY_BUDGET_INSUFFICIENT", "message", "token_budget", "mandatory_tokens_required", "mandatory_indices"}}` |
| 413 | Body larger than `MAX_REQUEST_BYTES` | `{"detail": "Request body too large"}` |
| 422 | Validation failed (limits, unknown or unavailable model, hybrid unavailable) | FastAPI validation list or `{"detail": "..."}` |
| 429 | Rate limit exceeded | `{"detail": "Rate limit exceeded. Try again later."}` + `Retry-After` header |
| 503 | Claude counting failed (network, key, Anthropic rate limit) | `{"detail": {"code": "TOKEN_COUNT_UNAVAILABLE", "message"}}` |

### 6.7 Example with curl

```bash
curl -X POST http://127.0.0.1:8000/api/v1/optimization/analyze \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Could you please explain recursion?\nThank you!","level":"balanced"}'
```

---

## 7. Configuration

### 7.1 Backend (`apps/api/.env`)

Every setting is an environment variable. Real environment variables override `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./tokenwise.db` | SQLAlchemy URL. MySQL: `mysql+pymysql://user:pass@host:3306/tokenwise` |
| `RECORD_METRICS` | `true` | Store anonymous token counts per run |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed website origins |
| `ANTHROPIC_API_KEY` | *(empty)* | Enables Claude models (needs `claude` extra) |
| `SEMANTIC_RANKING` | `true` | Use embeddings when the `semantic` extra is installed |
| `SEMANTIC_MODEL` | `BAAI/bge-small-en-v1.5` | Any fastembed-supported model |
| `SEMANTIC_RELEVANCE_THRESHOLD` | `0.62` | Cosine at which a block counts as relevant |
| `RATE_LIMIT_REQUESTS` | `30` | Requests per window per client IP (analysis endpoints) |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Window length |
| `RATE_LIMIT_BACKEND` | `memory` | `memory` (per process) or `redis` (shared) |
| `REDIS_URL` | *(empty)* | Required for `redis`, e.g. `rediss://…` (Upstash) |
| `TRUST_PROXY_HEADERS` | `false` | Use `X-Forwarded-For` as the client IP. Enable only behind a trusted proxy. |
| `MAX_REQUEST_BYTES` | `262144` | Maximum request body (256 KiB) |

### 7.2 Frontend (`apps/web/.env.local`)

| Variable | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | API base URL. Baked in at **build time**, so rebuild after changing it. |

---

## 8. Frontend

### 8.1 Data flow

| Concern | Where |
|---|---|
| HTTP calls and error messages | `lib/api.ts`: `getJson`, `postJson`, `describeError` |
| Models, levels, semantic availability | `lib/models.ts`: `useCapabilities()` (fetched once and cached; falls back to GPT-4o mini if the API is offline) |
| Per-feature endpoints | `features/*/api.ts` |
| Types mirroring the backend | `features/*/types.ts` |
| Local history | `features/history/storage.ts` (localStorage `tokenwise:history:v1`, max 20, validated on load) and `useHistory()` |
| Theme | `components/layout/ThemeToggle.tsx` plus the inline script in `app/layout.tsx` (localStorage `tokenwise:theme`) |

### 8.2 Shared components

| Component | Use |
|---|---|
| `DashboardShell` | Sidebar, top bar, theme toggle |
| `PageHeader` | Kicker, title with accent dot, description, actions |
| `Panel`, `Notice` | Titled result card; muted info note |
| `MetricGrid` | Three-number stat cards |
| `ProgressBar` | Accessible percentage bar |
| `ModelOptions`, `RemoteCountingNote` | Model `<option>`s grouped by provider; privacy note for Claude |
| `useCopyToClipboard` | Copy with auto-resetting "Copied!" state |

### 8.3 Styling

- **Load order** (in `app/globals.css`): base → marketing → workspace → optimizer →
  components → dashboard (theme tokens) → responsive.
- **Theme tokens:** `--workspace-bg/surface/text/muted/border/accent` on `.app-shell`,
  with a dark set for `data-theme="dark"` or OS dark mode.
- **Breakpoints:** 1080 px, 800 px (the sidebar becomes horizontal tabs) and 580 px
  (single column).
- **Reduced motion:** animations are disabled under `prefers-reduced-motion`.

---

## 9. Data, privacy and security

### What is stored where

| Data | Location | Retention |
|---|---|---|
| Prompt text, queries, context | **Not stored** on the server | — |
| Token counts per run (feature, model, strategy, counts, %) | Server DB table `analysis_runs` | Until deleted; turn off with `RECORD_METRICS=false` |
| Your last 20 runs (counts) | Browser localStorage | Until you clear site data |
| Prompt text for a run | Browser localStorage, **only** with the per-run opt-in | Same |
| Theme choice | Browser localStorage | Same |

### Third parties

| When | What is sent | To |
|---|---|---|
| A Claude model is selected | The text being measured | Anthropic (`count_tokens`) |
| First semantic use | Nothing about you (model download only) | Hugging Face |

### Protections

| Protection | Implementation |
|---|---|
| Body size cap | `RequestSizeLimitMiddleware` reads the body before routing; 413 if too large, including streamed bodies |
| Rate limiting | `RateLimitMiddleware` on `POST /optimization/analyze` and `POST /context/select`; per IP; memory or Redis; Redis fails open and logs a warning |
| Spoofed IPs | `X-Forwarded-For` is ignored unless `TRUST_PROXY_HEADERS=true` |
| Input validation | Pydantic: lengths, byte size, NUL characters, index ranges, model availability |
| CORS | Only `CORS_ORIGINS`; `GET`/`POST` only; `Content-Type` header only; no credentials |
| Secrets | `.env` files are git-ignored |

**Before public hosting, add:**
- Authentication.
- Database migrations (Alembic).
- A reviewed CORS list.

---

## 10. Testing and quality checks

```powershell
# Backend (apps/api)
.\.venv\Scripts\python.exe -m pytest -q          # 127 tests
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe scripts\benchmark_haco.py

# Frontend (repository root)
npm run typecheck
npm run lint
npm run build
npm run format:check
```

`tests/conftest.py` isolates the suite:
- It uses a temporary SQLite database.
- It turns off embeddings and the Claude key, so results are deterministic.
- It resets injected fakes after each test.

The Claude, embedding and Redis tests use **fakes**, so no network access is needed.

| Area | Test files |
|---|---|
| Compression | `test_compression.py`, `test_optimizer.py`, `test_optimizer_regressions.py`, `test_haco_integration.py` |
| Token counting and models | `test_tokenizer.py`, `test_token_budget_accuracy.py` |
| Ranking and selection | `test_bm25.py`, `test_token_budget.py`, `test_mandatory_context.py`, `test_mandatory_api.py`, `test_retention_safety.py`, `test_semantic_and_remote.py` |
| Quality and prompts | `test_quality.py`, `test_quality_api.py`, `test_prompt_composer.py`, `test_token_savings.py`, `test_context_api.py` |
| Similarity | `test_jaccard.py` |
| Security and infrastructure | `test_security_validation.py`, `test_request_size_security.py`, `test_rate_limit_security.py`, `test_cors_security.py`, `test_shared_infra.py` |

---

## 11. Deployment

The website and the API deploy separately.

| Part | Good hosts | Notes |
|---|---|---|
| `apps/web` | Vercel, Netlify | Set `NEXT_PUBLIC_API_URL` to the public API URL, then rebuild |
| `apps/api` | Render, Railway, Fly.io, a VPS; Vercel (Python runtime) | Python 3.11+ |

### 11.1 API on Render (long-running server)

- **Root directory:** `apps/api`
- **Build command:** `pip install ".[claude,redis]"`. Add `semantic` if the instance has
  memory for it.
- **Start command:**
  ```
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
- **Environment:**
  - `CORS_ORIGINS=https://your-site.example`
  - `TRUST_PROXY_HEADERS=true`
  - optional: `ANTHROPIC_API_KEY`, `DATABASE_URL`

### 11.2 API on Vercel (serverless)

- **Project root:** `apps/api`
- **Entry point:** `index.py`
- **Dependencies:** `requirements.txt` (the `semantic` extra is excluded; too large for
  serverless).
- **Environment:**
  - `CORS_ORIGINS`
  - `TRUST_PROXY_HEADERS=true`
  - `RATE_LIMIT_BACKEND=redis` and `REDIS_URL`, so every instance shares one limit
    (e.g. Upstash).
  - `DATABASE_URL` pointing to a hosted database. SQLite on serverless is temporary.

> `index.py` and `requirements.txt` have not been tested on a real Vercel deployment.
> Check `/api/v1/health` after the first deploy.

### 11.3 Website on Vercel or Netlify

- **Root / package directory:** `apps/web` (the npm workspace root is the repository root).
- **Environment:** `NEXT_PUBLIC_API_URL=https://your-api.example`, no trailing slash.
- **After it is live:** add the site's URL to the API's `CORS_ORIGINS`.

---

## 12. Extending TokenWise

### Add a model

1. Add a `ModelInfo(...)` line to `apps/api/app/engine/models.py`:
   - OpenAI-style: set `encoding` (`o200k_base` or `cl100k_base`).
   - Claude: leave `encoding` empty, so it is counted by Anthropic.
2. Restart the API. The website picks it up from `/models` automatically.
3. `test_tokenizer.py` checks local models against tiktoken.

### Add a compression rule

1. Write a function `(lines, result) -> lines` in `engine/compression.py` that:
   - skips code (`_is_code_line`, or prose edits through `_edit_prose`);
   - increments `result.changes["your_rule"]`;
   - updates `result.removed_lines` when it removes whole lines.
2. Add a description to `RULE_DESCRIPTIONS`.
3. Call it from `compress()` at the right level.
4. Add tests to `test_compression.py`:
   - one showing the saving;
   - one proving that code and opposite instructions are untouched.

### Add an API feature

Create `app/features/<name>/` with `schemas.py`, `service.py` and `router.py`, then
include the router in `app/api/router.py`. Keep algorithms in `engine/`.

### Add a page

1. Create `apps/web/src/features/<name>/` with `components/`, `api.ts` and `types.ts`.
2. Add `app/(dashboard)/<name>/page.tsx` wrapping the feature in `DashboardShell`.
3. Add a link to the `navigation` list in `DashboardShell.tsx`.

---

## 13. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| "Could not reach the TokenWise API" | API not running, wrong URL, or CORS | Start terminal 1; check `NEXT_PUBLIC_API_URL`; add the site origin to `CORS_ORIGINS` |
| Optimizer returns the original text | Nothing safe to remove at this level, or edits did not reduce tokens | Read **What changed** and the warnings; try **Aggressive**; review the similar-line hints |
| Claude models greyed out ("needs API key") | No key, or `anthropic` not installed | `pip install -e ".[claude]"`, set `ANTHROPIC_API_KEY`, restart |
| 503 `TOKEN_COUNT_UNAVAILABLE` | Anthropic unreachable, invalid key, or rate limited | Check the key and network; retry |
| Hybrid ranking option disabled | `semantic` extra missing or model download failed | `pip install -e ".[semantic]"`; allow the one-time download; check the API logs |
| First context request is slow | Embedding model loading (~5 s) | Normal, once per server start |
| 429 Too many requests | Rate limit | Wait for `Retry-After`, or raise `RATE_LIMIT_REQUESTS` |
| 409 on context selection | Mandatory blocks exceed the budget | Raise the budget or unmark blocks |
| Port 8000 or 3000 in use | An old process is still running | Close the old terminal or kill the process |
| Activation script blocked on Windows | Execution policy | Call `.\.venv\Scripts\python.exe` directly, as shown above |
| Production site still calls localhost | `NEXT_PUBLIC_API_URL` changed after the build | Set it, then rebuild and redeploy |

---

## 14. Known limitations

- **Rule-based compression.** It does not understand the prompt; it removes only
  patterns that are safe by design. Always review the output.
- **English-oriented rules.** Filler phrases, wordy phrases, stopwords and stemming are
  English. Other languages get whitespace and duplicate removal only.
- **BM25 needs shared words.** Synonyms with no overlap ("library" vs "dependencies") are
  missed unless hybrid ranking is enabled.
- **The default embedding model is small.** Very short queries can't be separated reliably
  ("library rules": relevant 0.60 vs unrelated 0.58). Fuller questions work better, or set
  a larger `SEMANTIC_MODEL`.
- **Embeddings ignore polarity.** That is why they never delete anything and every
  semantic match is checked for negation.
- **Greedy selection is not globally optimal.** A smaller lower-ranked block may fit where
  a larger higher-ranked one did not; rank order is respected deliberately.
- **Claude counting needs the network and a key, and sends text to Anthropic.**
- **Token counts cover text only.** Chat formatting and system overhead added by
  providers at request time are not included.
- **No authentication.** Add it before exposing the API publicly.
- **Tables are created automatically on startup.** Use Alembic migrations for production
  schema changes.

---

## 15. Glossary

| Term | Meaning |
|---|---|
| **Token** | The unit an LLM reads and bills by; roughly ¾ of an English word |
| **Tokenizer / BPE** | Splits text into tokens; Byte-Pair Encoding is the method OpenAI uses |
| **tiktoken** | OpenAI's open-source tokenizer library |
| **HACO** | The project's name for its context-optimization pipeline |
| **BM25** | Classic search ranking formula based on word frequency and rarity |
| **IDF** | Inverse document frequency: rare words weigh more |
| **Jaccard similarity** | Shared words ÷ all words between two texts |
| **Embedding** | A vector representing a text's meaning; similar texts have similar vectors |
| **Cosine similarity** | Similarity of two vectors, from −1 to 1 (here typically 0.4–0.95) |
| **Hybrid ranking** | BM25 combined with embedding similarity |
| **Stemming** | Reducing words to a common root ("libraries" → "library") |
| **Stopwords** | Very common words ignored for relevance ("the", "explain", "please") |
| **Mandatory block** | Context that must always be kept, regardless of relevance |
| **Token budget** | Maximum tokens allowed for the selected context |
| **Greedy knapsack** | Fill a budget by taking the best-ranked items that still fit |
| **Fail open** | If the rate-limit store is down, allow requests instead of blocking everyone |
