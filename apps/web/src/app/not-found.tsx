import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/brand/Logo";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="signin-page">
      <div className="signin-card">
        <Logo href="/" />
        <h1>Page not found</h1>
        <p className="muted">
          This page doesn&apos;t exist. It may have moved, or the link may be
          mistyped.
        </p>
        <Link href="/optimizer" className="optimize-button signin-button">
          Go to the Prompt Optimizer
        </Link>
        <Link href="/" className="signin-guest">
          Back to the home page →
        </Link>
      </div>
    </main>
  );
}
