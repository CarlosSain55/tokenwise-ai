/**
 * Sign-in with Auth.js (next-auth v5).
 *
 * Providers turn on automatically when their environment variables are set:
 *   GitHub  AUTH_GITHUB_ID + AUTH_GITHUB_SECRET
 *   Google  AUTH_GOOGLE_ID + AUTH_GOOGLE_SECRET
 *   Dev     AUTH_DEV_LOGIN=true (never in production builds): sign in with just a name,
 *           so the account features can be tried locally without OAuth setup.
 *
 * Sessions are stateless JWT cookies (AUTH_SECRET). The FastAPI backend never sees
 * this cookie; it receives a short-lived token from /api/token instead.
 */
import NextAuth from "next-auth";
import type { Provider } from "next-auth/providers";
import Credentials from "next-auth/providers/credentials";
import GitHub from "next-auth/providers/github";
import Google from "next-auth/providers/google";

const env = process.env;

/** Emails allowed to see the admin pages (Overview, History). Comma-separated. */
const adminEmails = new Set(
  (env.ADMIN_EMAILS ?? "")
    .split(",")
    .map((email) => email.trim().toLowerCase())
    .filter(Boolean),
);

export function isAdminEmail(email: string | null | undefined): boolean {
  return Boolean(email) && adminEmails.has(email!.toLowerCase());
}

export const devLoginEnabled =
  env.NODE_ENV !== "production" && env.AUTH_DEV_LOGIN === "true";

export interface ProviderInfo {
  id: string;
  name: string;
}

const providers: Provider[] = [];
/** OAuth providers shown as buttons on the sign-in page (dev login has its own form). */
export const providerList: ProviderInfo[] = [];

if (env.AUTH_GITHUB_ID && env.AUTH_GITHUB_SECRET) {
  providers.push(GitHub);
  providerList.push({ id: "github", name: "GitHub" });
}
if (env.AUTH_GOOGLE_ID && env.AUTH_GOOGLE_SECRET) {
  providers.push(Google);
  providerList.push({ id: "google", name: "Google" });
}
if (devLoginEnabled) {
  providers.push(
    Credentials({
      id: "dev",
      name: "Developer login",
      credentials: { name: { label: "Name", type: "text" } },
      authorize: async (credentials) => {
        const name =
          String(credentials?.name ?? "")
            .trim()
            .slice(0, 40) || "Developer";
        const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
        return { id: slug, name, email: `${slug}@dev.local` };
      },
    }),
  );
}

/** Sign-in works only with a session secret, an API secret and at least one provider. */
export const authEnabled = Boolean(
  env.AUTH_SECRET && env.API_TOKEN_SECRET && providers.length > 0,
);

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers,
  session: { strategy: "jwt" },
  pages: { signIn: "/signin" },
  trustHost: true,
  callbacks: {
    jwt({ token, account }) {
      // Stable, provider-scoped id such as "github:12345" (set once, at sign-in).
      if (account)
        token.sub = `${account.provider}:${account.providerAccountId}`;
      return token;
    },
    session({ session, token }) {
      if (token.sub) session.user.id = token.sub;
      session.user.isAdmin = isAdminEmail(token.email);
      return session;
    },
  },
});
