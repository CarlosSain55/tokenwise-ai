# TokenWise architecture

Monorepo with two independent apps: a feature-oriented **Next.js** frontend and a
layered **FastAPI** modular monolith. They talk over JSON (`/api/v1/*`) only.

## Directory map

```
tokenwise-ai/
├── apps/
│   ├── api/                      FastAPI backend (Python 3.11+)
│   │   ├── app/
│   │   │   ├── main.py           App factory: middleware + routers
│   │   │   ├── core/config.py    Settings from .env (DB, CORS, rate limits, sign-in)
│   │   │   ├── core/auth.py      Verifies sign-in tokens issued by the web app
│   │   │   ├── api/              Router assembly (/api/v1): /health, /models, /stats,
│   │   │   │                     /tokens/count, /me, /me/history
│   │   │   ├── engine/           Pure HACO algorithms (no HTTP, no DB)
│   │   │   │   ├── models.py         model registry (single source of truth)
│   │   │   │   ├── tokenizer.py      count_tokens(): tiktoken or Claude API
│   │   │   │   ├── claude_tokens.py  exact Claude counts (Anthropic count_tokens)
│   │   │   │   ├── compression.py    safe/balanced/aggressive prompt compression
│   │   │   │   ├── deduplication.py  adjacent exact-line removal (legacy helper)
│   │   │   │   ├── text.py           tokenize, stopwords, stemming, negation check
│   │   │   │   ├── jaccard.py        line similarity (advisory)
│   │   │   │   ├── semantic.py       optional local embeddings (fastembed)
│   │   │   │   ├── bm25.py           word-based relevance ranking
│   │   │   │   ├── ranking.py        BM25 or hybrid BM25 + embeddings
│   │   │   │   ├── token_budget.py   budgeted selection + mandatory blocks
│   │   │   │   ├── composer.py       final prompt assembly
│   │   │   │   └── quality.py        coverage diagnostics
│   │   │   ├── features/         One folder per API feature
│   │   │   │   ├── optimization/ router.py → service.py → schemas.py
│   │   │   │   └── context/      router.py → service.py → schemas.py
│   │   │   ├── middleware/       Request-size and rate limiting (pure ASGI)
│   │   │   └── db/               SQLAlchemy tables (analysis_runs, users, user_runs),
│   │   │                         metrics.py, users.py, migrate.py
│   │   ├── migrations/           Alembic migrations (run automatically at startup)
│   │   ├── tests/                pytest suite
│   │   └── scripts/              benchmark_haco.py → reports/
│   └── web/                      Next.js frontend
│       └── src/
│           ├── auth.ts           Auth.js config (Google, GitHub, local dev login)
│           ├── app/              Routes only (thin pages) + /signin, /api/auth, /api/token
│           ├── features/<name>/  components/, api.ts, types.ts
│           │   ├── optimizer/    Prompt Optimizer
│           │   ├── context/      Context Selection
│           │   ├── history/      Browser-local history (storage.ts, useHistory.ts)
│           │   └── landing/      Marketing page
│           ├── components/       Shared UI
│           │   ├── layout/       DashboardShell, PageHeader, ThemeToggle, navbar
│           │   ├── ui/           Panel, MetricGrid, ProgressBar, ModelOptions
│           │   └── brand/        Logo
│           ├── hooks/            useCopyToClipboard
│           ├── lib/session.tsx   Sign-in state (AuthProvider, useAuth)
│           ├── lib/apiToken.ts   Short-lived API token cache
│           ├── lib/diff.ts       Word-level Myers diff (undo per edit)
│           ├── lib/chunk.ts      Document auto-split
│           ├── lib/              api.ts (fetch + errors), models.ts, format.ts
│           ├── styles/           CSS, imported in order by app/globals.css
│           └── (e2e/, playwright.config.ts, vitest.config.mts: tests)
└── docs/
```

## Sign-in flow

Browser → Auth.js (Google/GitHub) → session cookie on the website → `/api/token` issues a
10-minute HS256 token → browser sends `Authorization: Bearer` to FastAPI → `core/auth.py`
verifies it and finds/creates the `users` row. Guests send no token.

## Layering rules

- **Backend:** `router` (HTTP, status codes) → `service` (use case) → `engine` (algorithms).
  The engine never imports from `features`, FastAPI, or the database.
- **Frontend:** `app/` pages only compose a shell and a feature component.
  Features may import from `components/`, `hooks/`, `lib/`; shared code never imports features.
- **Supported models** are defined once, in `engine/models.py`. The web app loads them
  from `GET /api/v1/models` (`useCapabilities()` in `web/src/lib/models.ts`).

## Request flow

1. **Optimizer** – `POST /api/v1/optimization/analyze` (`level`: safe | balanced |
   aggressive): count tokens → compress prose (code untouched) → keep the original if
   no tokens were saved → list applied changes → report similar lines (words, and
   meaning when embeddings are installed, flagging possible opposite meanings).
2. **Context selection** – `POST /api/v1/context/select` (`ranking`: auto | lexical |
   hybrid): reserve mandatory blocks (409 if they exceed the budget) → rank blocks →
   add relevant blocks greedily while they fit (exact recount for local tokenizers;
   per-block planning + one exact check for Claude) → compose prompts → diagnostics.
3. Both endpoints record **token counts only** in `analysis_runs`; `GET /api/v1/stats`
   returns aggregates.

## Scope

Compression is rule-based and never touches fenced code, inline code or code-like
lines. It returns the original if tokens did not go down. Opposite instructions
("Allow X" / "Do not allow X") are never merged. Token counts are exact: tiktoken for
OpenAI/Copilot GPT models, Anthropic's API for Claude (opt-in, needs a key).

Embeddings measure topic, not polarity, and the default small model struggles with very
short queries; meaning-based results are used for ranking and hints, never for deleting.

## Security

- Prompt bodies are never stored server-side. History lives in the browser's
  localStorage; prompt text is kept only with per-run opt-in.
- Request bodies are capped (`MAX_REQUEST_BYTES`) and analysis endpoints are
  rate-limited per client IP. `RATE_LIMIT_BACKEND=redis` shares the limit across all
  instances; `TRUST_PROXY_HEADERS=true` uses the real client IP behind a proxy.
- Choosing a Claude model sends the measured text to Anthropic for counting (shown in UI).
- CORS accepts only origins from `CORS_ORIGINS`.
- Do not expose FastAPI publicly without authentication.

## Planned HACO iterations

1. Exact deduplication + model-appropriate token counting (done).
2. Jaccard similarity suggestions, human review required (done, advisory).
3. BM25 query-aware ranking + token-budget selection (done).
4. Embedding-based suggestions; evaluations for quality, latency, and regression safety.
