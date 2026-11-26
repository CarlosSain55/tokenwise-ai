import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // End-to-end tests build into their own folder so they can run while your
  // normal `npm run dev` server is open (Next allows one dev server per folder).
  distDir: process.env.NEXT_DIST_DIR || ".next",
};

export default nextConfig;
