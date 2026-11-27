import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // End-to-end tests build into their own folder so they can run while your
  // normal `npm run dev` server is open (Next allows one dev server per folder).
  distDir: process.env.NEXT_DIST_DIR || ".next",
  // The dev server only trusts "localhost" by default. Opening the site as
  // http://127.0.0.1:3000 or via the "Network:" address (e.g. 192.168.x.x) would
  // otherwise block its dev scripts: the page looks normal but buttons never work.
  // Each "*" matches one address part. Development only; no effect on production.
  allowedDevOrigins: ["127.0.0.1", "192.168.*.*", "10.*.*.*", "172.*.*.*"],
};

export default nextConfig;
