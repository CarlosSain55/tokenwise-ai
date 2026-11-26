# Coding standards

- **TypeScript:** strict, explicit API contracts, PascalCase React components, camelCase functions.
- **Python:** PEP 8, type hints, Ruff formatting, docstrings on non-obvious public algorithms.
- **Separation:** route components assemble features; `features/*/api.ts` handles API calls; backend `features/*/service.py` orchestrates, `engine/` implements algorithms.
- **Reuse before adding:** check `components/ui`, `hooks/`, `lib/` (web) and `engine/` (api) before writing new helpers. Use CSS classes with theme tokens instead of inline colors so dark mode keeps working.
- **No backup files in source:** don't commit `*.bak` copies; rely on version control.
- **Comments:** explain decisions, safety conditions, and counterintuitive behavior, rather than every obvious line.
- **Security:** environment variables for secrets; no raw prompt persistence by default.
- **Testing:** `npm run typecheck`, `npm run lint`, `npm run build`, `pytest`, and `ruff check`.
- **Git:** use small, reviewable commits; keep build outputs and `node_modules` ignored.
