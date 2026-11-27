"use client";

import Link from "next/link";
import { useEffect } from "react";

/** Shown instead of a blank page when a page crashes while rendering. */
export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="signin-page">
      <div className="signin-card" role="alert">
        <h1>Something went wrong</h1>
        <p className="muted">
          This page hit an unexpected problem. Your saved history is not
          affected.
          {error.digest && <> (Reference: {error.digest})</>}
        </p>
        <button
          type="button"
          className="optimize-button signin-button"
          onClick={reset}
        >
          Try again
        </button>
        <Link href="/" className="signin-guest">
          Back to the home page →
        </Link>
      </div>
    </main>
  );
}
