"use client";

import { useEffect, useState } from "react";
import { Server } from "lucide-react";
import { getJson } from "@/lib/api";
import { useAuth } from "@/lib/session";
import { formatNumber, formatPercent } from "@/lib/format";

interface GroupStat {
  name: string;
  runs: number;
  saved_tokens: number;
}

interface Stats {
  recording_enabled: boolean;
  total_runs: number;
  total_input_tokens: number;
  total_saved_tokens: number;
  average_reduction_percentage: number;
  by_feature: GroupStat[];
  by_model: GroupStat[];
}

/** Anonymous totals from the API database (all users, token counts only). Admin-only. */
export function ServerStats() {
  const { status } = useAuth();
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // /stats needs the admin's token: wait until the sign-in state is known.
    if (status === "loading") return;
    let active = true;
    getJson<Stats>("/api/v1/stats")
      .then((data) => active && setStats(data))
      .catch((cause: Error) => active && setError(cause.message));
    return () => {
      active = false;
    };
  }, [status]);

  return (
    <section className="activity-card server-stats">
      <h2>
        <Server size={18} aria-hidden /> All users on this server
      </h2>
      {error ? (
        <p>{error}</p>
      ) : !stats ? (
        <p role="status">Loading server statistics…</p>
      ) : !stats.recording_enabled && stats.total_runs === 0 ? (
        <p>Server statistics are turned off (RECORD_METRICS=false).</p>
      ) : (
        <>
          <dl className="stat-row">
            <div>
              <dt>Runs</dt>
              <dd>{formatNumber(stats.total_runs)}</dd>
            </div>
            <div>
              <dt>Tokens processed</dt>
              <dd>{formatNumber(stats.total_input_tokens)}</dd>
            </div>
            <div>
              <dt>Tokens saved</dt>
              <dd>{formatNumber(stats.total_saved_tokens)}</dd>
            </div>
            <div>
              <dt>Avg. reduction</dt>
              <dd>{formatPercent(stats.average_reduction_percentage)}</dd>
            </div>
          </dl>
          {stats.by_model.length > 0 && (
            <ul className="activity-recent">
              {stats.by_model.slice(0, 5).map((group) => (
                <li key={group.name}>
                  <span>{group.name}</span>
                  <span className="muted">{formatNumber(group.runs)} runs</span>
                  <span>−{formatNumber(group.saved_tokens)} tokens</span>
                </li>
              ))}
            </ul>
          )}
          <p className="field-hint">
            Only token counts are stored on the server — never prompt text.
          </p>
        </>
      )}
    </section>
  );
}
