import type { Metadata, Viewport } from "next";
import Script from "next/script";
import { authEnabled } from "@/auth";
import { AuthProvider } from "@/lib/session";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "TokenWise AI — Every token matters",
    template: "%s · TokenWise AI",
  },
  description:
    "Compress prompts, select relevant context within a token budget, and see exactly how many tokens and dollars you save.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

// Applies the saved theme before first paint to avoid a light/dark flash.
const themeScript = `try{var t=localStorage.getItem("tokenwise:theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" data-scroll-behavior="smooth" suppressHydrationWarning>
      <body>
        {/* next/script keeps React from warning about a raw <script> on client renders. */}
        <Script id="theme-init" strategy="beforeInteractive">
          {themeScript}
        </Script>
        <AuthProvider enabled={authEnabled}>{children}</AuthProvider>
      </body>
    </html>
  );
}
