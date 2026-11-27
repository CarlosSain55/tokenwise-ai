/**
 * Admin-only pages (Overview, History) are blocked here, before anything renders:
 * everyone who is not in ADMIN_EMAILS gets the normal "Page not found" (404), so the
 * pages do not even reveal that they exist. The pages check again (lib/admin.ts).
 */
import { NextResponse } from "next/server";
import { auth, authEnabled } from "@/auth";

const NOT_FOUND = "/_not-found-admin-only";

function notFound(url: string) {
  return NextResponse.rewrite(new URL(NOT_FOUND, url));
}

const adminGate = auth((request) => {
  if (!request.auth?.user?.isAdmin) return notFound(request.url);
  return NextResponse.next();
});

export default function proxy(
  ...args: Parameters<typeof adminGate>
): ReturnType<typeof adminGate> | NextResponse {
  const [request] = args;
  // Without sign-in configured there are no admins at all.
  if (!authEnabled) return notFound(request.url);
  return adminGate(...args);
}

export const config = {
  matcher: ["/dashboard/:path*", "/history/:path*"],
};
