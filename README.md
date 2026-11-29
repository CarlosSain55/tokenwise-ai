# TokenWise AI

**Less noise. More signal.** A learning-first, local-first full-stack MVP for token analysis and conservative prompt optimization.

## What is included

- **Next.js 16 + TypeScript + Tailwind CSS** website with dark cinematic landing, responsive white dashboard, original SVG logo, subtle motion, and a functional prompt optimizer.
- **FastAPI** prompt compression (safe / balanced / aggressive, code always protected), exact token counts for OpenAI/Copilot GPT models (tiktoken) and Claude (Anthropic API, optional). Five techniques: rule-based deduplication, Jaccard similarity, sentence-embedding cosine similarity, BM25 relevance to the main instruction, and constraint validation (tokens must go down; code, instructions and rules are protected).
- **SQLAlchemy** (SQLite default, MySQL optional) storing anonymous token-count metrics for the dashboard — never prompt text.
- **Optional sign-in** with Google/GitHub (Auth.js): history on every device, higher limits, Claude models. Guests can use everything else.
- Interactive diff with per-edit undo, cost per 1,000 requests, and a BM25 relevance panel that flags off-topic sentences.
- 186 API tests (including a 23-case algorithm suite with an HTML report), 18 web unit tests, 14 end-to-end browser tests, and GitHub Actions CI.

## Requirements

- Node.js 20.9+ (an active LTS release recommended), npm, Python 3.11+.
- No API keys, cloud deployment, or paid services required. Sign-in and Claude counting are optional (see `docs/DOCUMENTATION.md` sections 16 and 1).

## 1. First-time setup (PowerShell, repository root)

```powershell
npm install
Copy-Item apps/web/.env.example apps/web/.env.local

cd apps/api
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,all]"   # or ".[dev]" for the minimal set
Copy-Item .env.example .env
cd ../..
```

## 2. Run (one command, repository root)

```powershell
npm run dev
```

This starts the API and the website together and prints the link when both are ready:
http://localhost:3000/optimizer (API docs: http://127.0.0.1:8000/docs). Press **Ctrl + C**
to stop both. Use other ports with `npm run dev -- --api-port 8001 --web-port 3001`.
To run only the website: `npm run dev:web`.

## 3. Optional: use MySQL Workbench

Workbench is a GUI, not the database server. Install and start MySQL Community Server, then run in Workbench:

```sql
CREATE DATABASE IF NOT EXISTS tokenwise
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'tokenwise'@'localhost' IDENTIFIED BY 'replace-with-strong-local-password';
GRANT ALL PRIVILEGES ON tokenwise.* TO 'tokenwise'@'localhost';
```

Update `apps/api/.env` with `DATABASE_URL=mysql+pymysql://tokenwise:YOUR_PASSWORD@localhost:3306/tokenwise` (URL-encode reserved characters in passwords), then restart FastAPI. The demo creates its own tables on startup; use Alembic migrations for production.

## 4. Quality checks

Frontend (repository root):

```powershell
npm run lint
npm run typecheck
npm run build
npm audit
```

Backend (from `apps/api`, with the virtual environment active):

```powershell
pytest -q
ruff check .
python scripts/algorithm_suite.py   # automated algorithm tests + report
```

The algorithm suite runs 23 labelled prompts through the optimizer and checks each of the
five techniques (deduplication, Jaccard, embeddings, BM25, constraint validation). It writes
`reports/algorithm_suite.html` / `.md` / `.json` and exits with code 1 if any check fails.
Add cases in `scripts/algorithm_cases.json`.

## Design and security notes

- The homepage is dark and cinematic; the dashboard uses a bright neutral palette and restrained orange accents.
- Motion respects `prefers-reduced-motion`.
- Optional extras: `claude` (set `ANTHROPIC_API_KEY` for exact Claude counts; the text is sent to Anthropic), `semantic` (local embeddings, ~70 MB download on first use), `redis` (shared rate limits). See `apps/api/.env.example`.
- Compression never touches code and never returns more tokens than you sent. Review results before use.
- Browser history keeps the latest 20 runs; prompt text only with the per-run opt-in. The server stores token counts only.
- For hosted use, add authentication, authorization, rate limiting, proper migrations and reviewed CORS settings.

## Project layout (short)

```
apps/api/app/engine/     algorithms (compression, Jaccard, embeddings, BM25, relevance, tokenizer)
apps/api/app/features/   API features: router → service → schemas
apps/web/src/features/   UI features: components/, api.ts, types.ts
apps/web/src/components/ shared layout + UI primitives
```

**Put it online (free):** [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md), step by step with Neon and Vercel (API and website).

**Full documentation:** [`docs/DOCUMENTATION.md`](docs/DOCUMENTATION.md) covers usage, architecture, algorithms, API reference, configuration, deployment and troubleshooting. Also see `docs/architecture.md` (summary) and `docs/coding-standards.md` (conventions).
