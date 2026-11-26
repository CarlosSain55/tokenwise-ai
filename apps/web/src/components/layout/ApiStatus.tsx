"use client";

import { useEffect, useState } from "react";
import { API_URL } from "@/lib/api";

type Status = "checking" | "online" | "offline";

const CHECK_EVERY_MS = 30_000;

/** Live backend status in the top bar (checks /health every 30 s). */
export function ApiStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const response = await fetch(`${API_URL}/api/v1/health`, {
          cache: "no-store",
        });
        if (active) setStatus(response.ok ? "online" : "offline");
      } catch {
        if (active) setStatus("offline");
      }
    }
    void check();
    const timer = window.setInterval(check, CHECK_EVERY_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const label =
    status === "online"
      ? "API online"
      : status === "offline"
      ? "API offline — start the backend"
      : "Checking API…";

  return (
    <span className={`api-status api-${status}`} role="status">
      <span className="online-dot" aria-hidden /> {label}
    </span>
  );
}
