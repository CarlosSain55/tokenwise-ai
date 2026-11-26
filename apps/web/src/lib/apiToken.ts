/**
 * Short-lived FastAPI token for the signed-in user, fetched from /api/token and
 * cached until shortly before it expires. Guests (or disabled auth) get null.
 */

interface CachedToken {
  token: string | null;
  expiresAt: number; // seconds since epoch
}

const REFRESH_MARGIN_SECONDS = 60;

let enabled = false;
let cached: CachedToken | null = null;
let pending: Promise<string | null> | null = null;

/**
 * Called by AuthProvider on every render with the current sign-in state.
 * Idempotent: only a real change resets the cache. It runs during render (not in an
 * effect) because child components' effects run first and may already call the API.
 */
export function configureApiToken(isSignedIn: boolean) {
  if (enabled === isSignedIn) return;
  enabled = isSignedIn;
  cached = null;
  pending = null;
}

export function clearApiToken() {
  cached = null;
  pending = null;
}

export async function getApiToken(): Promise<string | null> {
  if (!enabled) return null;
  const now = Date.now() / 1000;
  if (cached && cached.expiresAt - REFRESH_MARGIN_SECONDS > now)
    return cached.token;

  pending ??= fetch("/api/token", { cache: "no-store" })
    .then(async (response) => {
      if (!response.ok) return { token: null, expiresAt: now + 30 };
      const data = (await response.json()) as {
        token: string;
        expiresAt: number;
      };
      return { token: data.token, expiresAt: data.expiresAt };
    })
    .catch(() => ({ token: null, expiresAt: now + 10 }))
    .then((result) => {
      cached = result;
      pending = null;
      return result.token;
    });
  return pending;
}
