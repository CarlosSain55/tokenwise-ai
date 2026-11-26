/**
 * Issue a short-lived API token for the signed-in user.
 *
 * The browser sends it to FastAPI as `Authorization: Bearer <token>`. FastAPI verifies
 * it with the same API_TOKEN_SECRET (see apps/api/app/core/auth.py).
 */
import { SignJWT } from "jose";
import { NextResponse } from "next/server";
import { auth, authEnabled } from "@/auth";

const TOKEN_TTL_SECONDS = 10 * 60;
const ISSUER = process.env.API_TOKEN_ISSUER ?? "tokenwise-web";
const AUDIENCE = process.env.API_TOKEN_AUDIENCE ?? "tokenwise-api";

const noStore = { "Cache-Control": "no-store" };

export async function GET() {
  if (!authEnabled) {
    return NextResponse.json(
      { error: "Sign-in is not configured" },
      { status: 404, headers: noStore },
    );
  }
  const session = await auth();
  const subject = session?.user?.id;
  if (!subject) {
    return NextResponse.json(
      { error: "Not signed in" },
      { status: 401, headers: noStore },
    );
  }

  const now = Math.floor(Date.now() / 1000);
  const expiresAt = now + TOKEN_TTL_SECONDS;
  const token = await new SignJWT({
    email: session.user?.email ?? undefined,
    name: session.user?.name ?? undefined,
  })
    .setProtectedHeader({ alg: "HS256", typ: "JWT" })
    .setSubject(subject)
    .setIssuer(ISSUER)
    .setAudience(AUDIENCE)
    .setIssuedAt(now)
    .setExpirationTime(expiresAt)
    .sign(new TextEncoder().encode(process.env.API_TOKEN_SECRET));

  return NextResponse.json({ token, expiresAt }, { headers: noStore });
}
