# Putting TokenWise AI online with Vercel (free)

Both parts run on Vercel as **two projects from the same GitHub repository**, plus a free
PostgreSQL database:

| Part | Service | Vercel project settings |
|---|---|---|
| Database (PostgreSQL) | [Neon](https://neon.tech) | 0.5 GB free; wakes in about 1 s |
| API (`apps/api`) | [Vercel](https://vercel.com), Python function | Root Directory `apps/api` |
| Website (`apps/web`) | Vercel, Next.js | Root Directory `apps/web` |

The repository already contains the Vercel settings:

- `apps/api/vercel.json` sends every URL to the Python function `apps/api/api/index.py`
  (the FastAPI app). Dependencies come from `apps/api/requirements.txt`.
- `apps/web/vercel.json` installs with npm 11 (npm 10 cannot resolve this dependency tree).

**All five algorithms work exactly as they do locally**, including sentence embeddings.
The embedding library makes the API about 330 MB, within Vercel's 500 MB limit for
Python functions. The model (~65 MB) downloads on the first request of each new instance
into the temporary folder, so that request takes about 5–10 s; later requests are fast.

Never commit `.env` or `.env.local`; they are git-ignored.

---

## 1. Make two secrets

Run this twice in a terminal and keep both values somewhere safe:

```powershell
node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))"
```

- **Secret A** → `API_TOKEN_SECRET`. The API and the website must use the *same* value.
- **Secret B** → `AUTH_SECRET`. Used by the website only.

## 2. Database: Neon

1. Create a project and copy the **connection string**, for example
   `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require`.
   Keep `?sslmode=require` at the end.
2. Create the tables once from your computer (in `apps/api`):

   ```powershell
   $env:DATABASE_URL = "postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require"
   .\.venv\Scripts\python.exe -c "from app.db.migrate import upgrade_to_head; upgrade_to_head()"
   Remove-Item Env:DATABASE_URL
   ```

   The API also runs migrations when it starts, but doing it once here means the first
   request never waits for it.

## 3. API: Vercel project 1

1. On vercel.com: **Add New → Project**, import `tokenwise-ai`.
2. **Root Directory:** `apps/api`. **Framework Preset:** Other. Leave the build and
   output settings empty.
3. **Environment Variables:**

   | Variable | Value |
   |---|---|
   | `ENVIRONMENT` | `production` |
   | `DATABASE_URL` | the Neon connection string (**required**: without it the API tries to write a SQLite file, which fails on Vercel) |
   | `CORS_ORIGINS` | your website URL, e.g. `https://tokenwise-web.vercel.app` (no trailing slash). Put a placeholder like `https://example.com` for now; you update it in step 5. |
   | `API_TOKEN_SECRET` | Secret A |
   | `ADMIN_EMAILS` | the email you sign in with (Google/GitHub). Comma-separate several. |
   | `TRUST_PROXY_HEADERS` | `true` |
   | `HF_TOKEN` | optional: a free read token from huggingface.co/settings/tokens, for faster and rate-limit-free model downloads |

   Do **not** set `SEMANTIC_RANKING=false`: that would switch embeddings off.

4. **Deploy.** Then open `https://<your-api>.vercel.app/api/v1/health/ready`. It should
   show `"status": "ok"`.
5. Optimize a prompt once on the website (step 4). The **Relevance** panel title should say
   **BM25 + EMBEDDINGS**: that confirms embeddings are running.

With `ENVIRONMENT=production` the API **refuses to start** with unsafe settings and the
Vercel function log (**Deployment → Logs**) says why:

- `CORS_ORIGINS` is empty or not `https://`;
- `API_TOKEN_SECRET` is shorter than 32 characters;
- `RATE_LIMIT_BACKEND=redis` without `REDIS_URL`.

**Rate limits (optional):** each Vercel instance counts requests separately. For one shared
limit, create a free Redis database at [Upstash](https://upstash.com) and add
`RATE_LIMIT_BACKEND=redis` and `REDIS_URL=rediss://...`.

## 4. Website: Vercel project 2

1. **Add New → Project** again and import the **same** repository.
2. **Root Directory:** `apps/web`. Vercel detects Next.js. Keep "Include files outside
   the root directory" switched on (the default): the install runs from the repository root.
3. **Environment Variables:**

   | Variable | Value |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | `https://<your-api>.vercel.app` from step 3 (no trailing slash) |
   | `AUTH_SECRET` | Secret B |
   | `API_TOKEN_SECRET` | Secret A (same as the API) |
   | `ADMIN_EMAILS` | the same list as the API |
   | `AUTH_GITHUB_ID` / `AUTH_GITHUB_SECRET` | from step 6 (optional) |
   | `AUTH_GOOGLE_ID` / `AUTH_GOOGLE_SECRET` | from step 6 (optional) |

   Do **not** set `AUTH_DEV_LOGIN`. The name-only developer login never works in
   production builds anyway.
4. **Deploy.**

`NEXT_PUBLIC_API_URL` is baked in at build time: redeploy the website after you change it.

## 5. Connect the two

1. Copy the website's URL (e.g. `https://tokenwise-web.vercel.app`).
2. In the **API** project: Settings → Environment Variables → set `CORS_ORIGINS` to it.
3. API project → Deployments → latest → **Redeploy** (environment changes apply only to
   new deployments).

If you later add a custom domain to the website, add it to `CORS_ORIGINS` too
(comma-separated) and redeploy the API.

## 6. Sign-in (needed for the admin pages)

Without sign-in everyone is a guest: the optimizer works, but nobody can
open **Overview** or **History**. To use them, set up at least one provider:

- **GitHub:** Settings → Developer settings → OAuth Apps → New.
  - Homepage: `https://<your-site>`
  - Callback URL: `https://<your-site>/api/auth/callback/github`
- **Google:** Google Cloud Console → APIs & Services → Credentials → OAuth client ID
  (Web application).
  - Authorized redirect URI: `https://<your-site>/api/auth/callback/google`

Put the IDs and secrets into the **website** project and redeploy it.

## 7. Who can see what

| Page / endpoint | Guests and normal users | Admins (`ADMIN_EMAILS`) |
|---|---|---|
| Home, Prompt Optimizer | ✓ | ✓ |
| Overview (`/dashboard`), History (`/history`) | "Page not found" (404); hidden from the menu | ✓ |
| API `GET /api/v1/stats` | 401 / 403 | ✓ |

Set the **same** `ADMIN_EMAILS` in both projects. Letter case does not matter.

## 8. Keep secrets secret

- Secrets go **only** into the Vercel dashboards, never into a file you commit.
  Only `.env.example` files (no values) are in git.
- Only `NEXT_PUBLIC_API_URL` reaches visitors' browsers. Everything else (`AUTH_SECRET`,
  `API_TOKEN_SECRET`, `ADMIN_EMAILS`, OAuth secrets) stays on the server.
- In production the API hides its interactive docs (`/docs`, `/openapi.json`) and its
  server name, and errors show only a reference id. The details go to the function log.
- If a secret ever leaks, make a new one and replace it in both projects.

## 9. Check that it works

1. `https://<your-api>.vercel.app/api/v1/health/ready` shows `ok`.
2. Open the site: the top bar shows **API online**.
3. Optimize the sample prompt. The first request after a quiet period can take 5–10 s
   (model download); the Relevance panel says **BM25 + EMBEDDINGS**.
4. Sign in with your admin email: **Overview** and **History** appear in the menu.
5. In a private window (as a guest), `/dashboard` shows "Page not found".

Every push to `main` redeploys both projects automatically.

## Troubleshooting

| Problem | Fix |
|---|---|
| API log: `Refusing to start in production` | Read the listed problems and fix those variables, then redeploy the API |
| API returns 500 on every request | Check the function log; usually `DATABASE_URL` is missing or wrong |
| Site says "Could not reach the TokenWise API" | Check `NEXT_PUBLIC_API_URL` and redeploy the site; make sure the API's `CORS_ORIGINS` exactly matches the site URL, then redeploy the API |
| "Your session expired. Sign in again." | `API_TOKEN_SECRET` differs between the two projects |
| Signed in, but no Overview/History | Your sign-in email is not in `ADMIN_EMAILS` in the website project (menu and pages) or the API project (statistics) |
| `health/ready` says `database: unreachable` | Check the Neon connection string and `?sslmode=require` |
| Website build fails during install | Make sure the Root Directory is `apps/web` and "Include files outside the root directory" is on |
| Relevance panel says only "BM25" | Embeddings could not load: check the API function log, and that `SEMANTIC_RANKING` is not set to `false` |

## Alternative: API on Render

`render.yaml` still describes the API as a Render web service (New → Blueprint). Note that
it switches embeddings **off** (`SEMANTIC_RANKING=false`) because the free plan's 512 MB of
memory is too small for the model, and it sleeps after 15 minutes idle. Prefer Vercel.
