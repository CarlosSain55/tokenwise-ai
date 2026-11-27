import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";
const apiUrl = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");
const apiOrigin = new URL(apiUrl).origin;
const httpsDeployment = apiOrigin.startsWith("https://");

/**
 * Content Security Policy ("without nonces" setup from the Next.js CSP guide).
 * The browser may only load this site's own code and talk to this site + the API.
 * Production only: the dev server needs eval and websockets for hot reload.
 */
const csp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' blob: data:",
  "font-src 'self'",
  `connect-src 'self' ${apiOrigin}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  ...(httpsDeployment ? ["upgrade-insecure-requests"] : []),
].join("; ");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=()",
  },
  ...(isDev ? [] : [{ key: "Content-Security-Policy", value: csp }]),
  ...(httpsDeployment
    ? [
        {
          key: "Strict-Transport-Security",
          value: "max-age=31536000; includeSubDomains",
        },
      ]
    : []),
];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // End-to-end tests build into their own folder so they can run while your
  // normal `npm run dev` server is open (Next allows one dev server per folder).
  distDir: process.env.NEXT_DIST_DIR || ".next",
  // The dev server only trusts "localhost" by default. Opening the site as
  // http://127.0.0.1:3000 or via the "Network:" address (e.g. 192.168.x.x) would
  // otherwise block its dev scripts: the page looks normal but buttons never work.
  // Each "*" matches one address part. Development only; no effect on production.
  allowedDevOrigins: ["127.0.0.1", "192.168.*.*", "10.*.*.*", "172.*.*.*"],
  async headers() {
    return [{ source: "/(.*)", headers: securityHeaders }];
  },
};

export default nextConfig;
