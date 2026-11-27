"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogIn, LogOut, UserRound } from "lucide-react";
import { signOutEverywhere, useAuth } from "@/lib/session";

/** Sign-in button for guests; name and sign-out for signed-in users. */
export function UserMenu() {
  const { enabled, status, user } = useAuth();
  const pathname = usePathname();

  if (!enabled) return null;
  if (status === "loading") {
    return <span className="user-menu muted" aria-busy="true" />;
  }

  if (!user) {
    return (
      <Link
        className="user-menu sign-in-link"
        href={`/signin?callbackUrl=${encodeURIComponent(
          pathname || "/optimizer",
        )}`}
      >
        <LogIn size={15} aria-hidden /> Sign in
      </Link>
    );
  }

  return (
    <div className="user-menu">
      <span className="user-name" title={user.email ?? undefined}>
        <UserRound size={15} aria-hidden />
        {user.name ?? user.email ?? "Signed in"}
      </span>
      <button
        type="button"
        className="text-button"
        onClick={() => void signOutEverywhere()}
      >
        <LogOut size={14} aria-hidden /> Sign out
      </button>
    </div>
  );
}
