"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { formatNumber, formatPercent } from "@/lib/format";
import type { HistoryRecord } from "../types";
import { useHistory } from "../useHistory";
import { ServerStats } from "./ServerStats";

const TREND_RUNS = 7;
const RECENT_RUNS = 5;

function summarize(runs: HistoryRecord[]) {
  const input = runs.reduce((sum, run) => sum + run.original_tokens, 0);
  const saved = runs.reduce((sum, run) => sum + run.saved_tokens, 0);
  const reduction = runs.reduce(
    (sum, run) => sum + run.reduction_percentage,
    0,
  );
  return [
    { label: "Prompts optimized", value: formatNumber(runs.length) },
    { label: "Input tokens processed", value: formatNumber(input) },
    { label: "Tokens saved", value: formatNumber(saved) },
    {
      label: "Average reduction",
      value: runs.length ? formatPercent(reduction / runs.length) : "—",
    },
  ];
}

const formatDate = (iso: string) => new Date(iso).toLocaleDateString();

export function ActivityOverview() {
  const { records, source } = useHistory();
  const loading = records === null;
  const runs = records ?? [];
  const maxSaved = Math.max(1, ...runs.map((run) => run.saved_tokens));

  return (
    <>
      <PageHeader
        kicker="WORKSPACE OVERVIEW"
        title="Optimization overview"
        description={
          source === "account"
            ? "Your account history and anonymous totals from the server."
            : "Your recent analyses (saved in this browser) and anonymous totals from the server."
        }
        actions={
          <Link className="dark-cta" href="/optimizer">
            Optimize a prompt <ArrowUpRight size={16} />
          </Link>
        }
      />

      <div className="activity-metrics" aria-busy={loading}>
        {summarize(runs).map(({ label, value }) => (
          <div className="activity-card" key={label}>
            <span>{label}</span>
            <strong>{loading ? "—" : value}</strong>
          </div>
        ))}
      </div>

      <div className="activity-grid">
        <section className="activity-card">
          <h2>Token savings by run</h2>
          {loading ? (
            <p role="status">Loading activity…</p>
          ) : runs.length === 0 ? (
            <p>Run an optimization to see token savings here.</p>
          ) : (
            <ol className="activity-trend">
              {runs
                .slice(0, TREND_RUNS)
                .reverse()
                .map((run) => (
                  <li key={run.id}>
                    <time dateTime={run.created_at}>
                      {formatDate(run.created_at)}
                    </time>
                    <meter
                      min={0}
                      max={maxSaved}
                      value={run.saved_tokens}
                      aria-label="Tokens saved"
                    />
                    <span>{formatNumber(run.saved_tokens)}</span>
                  </li>
                ))}
            </ol>
          )}
        </section>

        <section className="activity-card">
          <h2>Recent activity</h2>
          {runs.length > 0 ? (
            <ul className="activity-recent">
              {runs.slice(0, RECENT_RUNS).map((run) => (
                <li key={run.id}>
                  <span>{run.model}</span>
                  <span className="muted">
                    −{formatNumber(run.saved_tokens)} tokens
                  </span>
                  <time dateTime={run.created_at}>
                    {formatDate(run.created_at)}
                  </time>
                </li>
              ))}
            </ul>
          ) : (
            <p>{loading ? "Loading activity…" : "No recorded runs yet."}</p>
          )}
          <Link href="/history">
            View history <ArrowUpRight size={14} />
          </Link>
          <Link href="/context">
            Select context <ArrowUpRight size={14} />
          </Link>
        </section>
      </div>
      <ServerStats />
    </>
  );
}
