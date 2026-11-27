# Putting TokenWise AI online (free)

Three free services, one for each part:

| Part | Service | Free plan notes |
|---|---|---|
| Database (PostgreSQL) | [Neon](https://neon.tech) | 0.5 GB; sleeps when idle, wakes in about 1 s |
| API (`apps/api`) | [Render](https://render.com) | Sleeps after 15 min idle; the first request then takes about 30–60 s |
| Website (`apps/web`) | [Vercel](https://vercel.com) | Hobby plan |

All three deploy from a GitHub repository, so push the project to GitHub first (a private
repository is fine). Never commit `.env` or `.env.local`; they are git-ignored.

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
2. Keep `?sslmode=require` at the end. The API converts `postgres://` and `postgresql://`
   to the right driver by itself, and creates its tables on first start (migrations run
   automatically).

## 3. API: Render

1. **New → Blueprint**, then pick the repository. Render reads [`render.yaml`](../render.yaml)
   and creates the `tokenwise-api` service.
2. Fill in the values it asks for:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string |
   | `CORS_ORIGINS` | your website URL, e.g. `https://tokenwise.vercel.app` (no trailing slash). Leave a placeholder until step 4, then come back. |
   | `API_TOKEN_SECRET` | Secret A |
   | `ADMIN_EMAILS` | the email you sign in with (Google/GitHub). Comma-separate several. |

3. Deploy, then open `https://<your-api>.onrender.com/api/v1/health/ready`. It should
   show `"status": "ok"`.

`render.yaml` already sets `ENVIRONMENT=production`. In production the API **refuses to
start** with unsafe settings, and the Render log says why:

- `CORS_ORIGINS` is empty or not `https://`;
- `API_TOKEN_SECRET` is shorter than 32 characters;
- `RATE_LIMIT_BACKEND=redis` without `REDIS_URL`.

It also logs warnings, for example for SQLite or an empty `ADMIN_EMAILS`.

## 4. Website: Vercel

1. **Add New → Project**, import the repository, and set **Root Directory** to `apps/web`.
2. Environment variables:

   | Variable | Value |
   |---|---|
   | `NEXT_PUBLIC_API_URL` | `https://<your-api>.onrender.com` (no trailing slash) |
   | `AUTH_SECRET` | Secret B |
   | `API_TOKEN_SECRET` | Secret A (same as the API) |
   | `ADMIN_EMAILS` | the same list as on Render |
   | `AUTH_GITHUB_ID` / `AUTH_GITHUB_SECRET` | from step 5 (optional) |
   | `AUTH_GOOGLE_ID` / `AUTH_GOOGLE_SECRET` | from step 5 (optional) |

   Do **not** set `AUTH_DEV_LOGIN`. The name-only developer login never works in
   production builds anyway.
3. Deploy. Copy the site URL into the API's `CORS_ORIGINS` on Render (step 3), and Render
   redeploys by itself.

`NEXT_PUBLIC_API_URL` is baked in at build time, so redeploy the website after you change it.

## 5. Sign-in (needed for the admin pages)

Without sign-in everyone is a guest: the optimizer and context tools work, but nobody can
open **Overview** or **History**. To use them, set up at least one provider:

- **GitHub:** Settings → Developer settings → OAuth Apps → New.
  - Homepage: `https://<your-site>`
  - Callback URL: `https://<your-site>/api/auth/callback/github`
- **Google:** Google Cloud Console → APIs & Services → Credentials → OAuth client ID
  (Web application).
  - Authorized redirect URI: `https://<your-site>/api/auth/callback/google`

Put the IDs and secrets into Vercel and redeploy.

## 6. Who can see what

| Page / endpoint | Guests and normal users | Admins (`ADMIN_EMAILS`) |
|---|---|---|
| Home, Prompt Optimizer, Context Selection | ✓ | ✓ |
| Overview (`/dashboard`), History (`/history`) | "Page not found" (404); hidden from the menu | ✓ |
| API `GET /api/v1/stats` | 401 / 403 | ✓ |

Set the **same** `ADMIN_EMAILS` on Vercel and Render. Letter case does not matter.

## 7. Keep secrets secret

- Secrets go **only** into the Render and Vercel dashboards, never into a file you commit.
  Only `.env.example` files (no values) are in git.
- Only `NEXT_PUBLIC_API_URL` reaches visitors' browsers. Everything else (`AUTH_SECRET`,
  `API_TOKEN_SECRET`, `ADMIN_EMAILS`, OAuth secrets) stays on the server.
- In production the API hides its interactive docs (`/docs`, `/openapi.json`) and its
  server name, and errors show only a reference id. The details go to the Render log.
- If a secret ever leaks, make a new one and replace it on both services.

## 8. Check that it works

1. `https://<your-api>/api/v1/health/ready` shows `ok`.
2. Open the site: the top bar shows **API online**. If the API was asleep, wait up to a
   minute.
3. Optimize the sample prompt.
4. Sign in with your admin email: **Overview** and **History** appear in the menu.
5. In a private window (as a guest), `/dashboard` shows "Page not found".

## Troubleshooting

| Problem | Fix |
|---|---|
| Render log: `Refusing to start in production` | Read the listed problems and fix those variables |
| Site says "Could not reach the TokenWise API" | Check `NEXT_PUBLIC_API_URL`, then redeploy the site; make sure `CORS_ORIGINS` exactly matches the site URL |
| "Your session expired. Sign in again." | `API_TOKEN_SECRET` differs between Vercel and Render |
| Signed in, but no Overview/History | Your sign-in email is not in `ADMIN_EMAILS` on Vercel (menu and pages) or on Render (statistics) |
| `health/ready` says `database: unreachable` | Check the Neon connection string and `?sslmode=require` |
