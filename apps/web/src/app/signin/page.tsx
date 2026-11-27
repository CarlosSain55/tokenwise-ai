import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { auth, authEnabled, devLoginEnabled, providerList } from "@/auth";
import { Logo } from "@/components/brand/Logo";
import { SignInButtons } from "./SignInButtons";

export const metadata: Metadata = { title: "Sign in" };

const ERRORS: Record<string, string> = {
  OAuthAccountNotLinked:
    "This email is already used with another sign-in method.",
  AccessDenied: "Sign-in was cancelled or denied.",
  Configuration:
    "Sign-in is misconfigured on the server. Check the AUTH_* settings.",
  CredentialsSignin: "Sign-in failed. Check the details and try again.",
};

/** Only allow redirects back into this site. */
function safeCallback(value: string | undefined): string {
  return value && value.startsWith("/") && !value.startsWith("//")
    ? value
    : "/optimizer";
}

export default async function SignInPage({
  searchParams,
}: {
  searchParams: Promise<{ callbackUrl?: string; error?: string }>;
}) {
  const { callbackUrl, error } = await searchParams;
  const target = safeCallback(callbackUrl);
  const session = authEnabled ? await auth() : null;
  if (session?.user) redirect(target);

  return (
    <main className="signin-page">
      <div className="signin-card">
        <Logo href="/" />
        <h1>Sign in</h1>
        <p className="muted">
          Free. Save your history to your account and use it on any device, with
          higher usage limits. We never see or store your password.
        </p>

        {error && (
          <p role="alert" className="error-banner">
            {ERRORS[error] ?? "Sign-in failed. Please try again."}
          </p>
        )}

        {!authEnabled ? (
          <p className="error-banner" role="status">
            Sign-in is not set up on this server yet. You can keep using
            TokenWise as a guest. (Admins: see “Sign-in setup” in the docs.)
          </p>
        ) : (
          <SignInButtons
            providers={providerList}
            devLogin={devLoginEnabled}
            callbackUrl={target}
          />
        )}

        <Link href={target} className="signin-guest">
          Continue as guest →
        </Link>
      </div>
    </main>
  );
}
