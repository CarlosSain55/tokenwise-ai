"use client";

/**
 * Sign-in state for client components. When sign-in is not configured on the
 * server, everything behaves as a guest and no auth requests are made.
 */
import { createContext, useContext, type ReactNode } from "react";
import { SessionProvider, signOut, useSession } from "next-auth/react";
import { clearApiToken, configureApiToken } from "./apiToken";

export interface AuthUser {
  id: string;
  name: string | null;
  email: string | null;
  image: string | null;
}

export interface AuthState {
  enabled: boolean;
  status: "loading" | "authenticated" | "unauthenticated";
  user: AuthUser | null;
}

const GUEST: AuthState = {
  enabled: false,
  status: "unauthenticated",
  user: null,
};
const AuthContext = createContext<AuthState>(GUEST);

function SessionBridge({ children }: { children: ReactNode }) {
  const { data, status } = useSession();
  const user: AuthUser | null = data?.user
    ? {
        id: data.user.id,
        name: data.user.name ?? null,
        email: data.user.email ?? null,
        image: data.user.image ?? null,
      }
    : null;

  // Synchronously, before children's effects can call the API (see apiToken.ts).
  configureApiToken(status === "authenticated");

  return (
    <AuthContext.Provider value={{ enabled: true, status, user }}>
      {children}
    </AuthContext.Provider>
  );
}

export function AuthProvider({
  enabled,
  children,
}: {
  enabled: boolean;
  children: ReactNode;
}) {
  if (!enabled) {
    return (
      <AuthContext.Provider value={GUEST}>{children}</AuthContext.Provider>
    );
  }
  return (
    <SessionProvider refetchOnWindowFocus={false}>
      <SessionBridge>{children}</SessionBridge>
    </SessionProvider>
  );
}

export function useAuth(): AuthState {
  return useContext(AuthContext);
}

export async function signOutEverywhere() {
  clearApiToken();
  configureApiToken(false);
  await signOut({ redirectTo: "/" });
}
