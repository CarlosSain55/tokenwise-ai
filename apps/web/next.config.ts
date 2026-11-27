import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // End-to-end tests build into their own folder so they can run while your
  // normal `npm run dev` server is open (Next allows one dev server per folder).
  distDir: process.env.NEXT_DIST_DIR || ".next",
  // The dev server only trusts "localhost" by default. Opening the site as
  // http://127.0.0.1:3000 would otherwise block its dev scripts, so the page looks
  // normal but buttons do nothing. (Development only; no effect on production.)
  allowedDevOrigins: ["127.0.0.1"],
};

export default nextConfig;
