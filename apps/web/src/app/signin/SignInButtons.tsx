"use client";

import { useState } from "react";
import { signIn } from "next-auth/react";
import type { ProviderInfo } from "@/auth";

interface Props {
  providers: ProviderInfo[];
  devLogin: boolean;
  callbackUrl: string;
}

/**
 * Client-side sign-in: next-auth's `signIn` finishes with a full page load, so every
 * part of the app (top bar, history, API token) starts with the new session.
 */
export function SignInButtons({ providers, devLogin, callbackUrl }: Props) {
  const [busy, setBusy] = useState<string | null>(null);
  const [name, setName] = useState("");

  return (
    <div className="signin-actions">
      {providers.map((provider) => (
        <button
          key={provider.id}
          type="button"
          className="optimize-button signin-button"
          disabled={busy !== null}
          onClick={() => {
            setBusy(provider.id);
            void signIn(provider.id, { redirectTo: callbackUrl });
          }}
        >
          {busy === provider.id
            ? "Redirecting…"
            : `Continue with ${provider.name}`}
        </button>
      ))}

      {devLogin && (
        <form
          className="dev-login"
          onSubmit={(event) => {
            event.preventDefault();
            setBusy("dev");
            void signIn("dev", { name, redirectTo: callbackUrl });
          }}
        >
          <label className="field">
            <span className="field-label">Developer login (local only)</span>
            <input
              name="name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Your name"
              maxLength={40}
              required
              autoComplete="off"
            />
          </label>
          <button
            type="submit"
            className="optimize-button signin-button"
            disabled={busy !== null}
          >
            {busy === "dev" ? "Signing in…" : "Sign in without Google/GitHub"}
          </button>
        </form>
      )}
    </div>
  );
}
