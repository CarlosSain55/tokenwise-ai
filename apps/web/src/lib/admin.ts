import { notFound } from "next/navigation";
import { auth, authEnabled } from "@/auth";

/** True when the current visitor is signed in with an email in ADMIN_EMAILS. */
export async function isAdminRequest(): Promise<boolean> {
  if (!authEnabled) return false;
  const session = await auth();
  return Boolean(session?.user?.isAdmin);
}

/**
 * Admin-only pages call this first. Everyone else gets the normal "Page not found"
 * page, so the public cannot tell admin pages exist. (The API enforces the same rule.)
 */
export async function requireAdminPage(): Promise<void> {
  if (!(await isAdminRequest())) notFound();
}
