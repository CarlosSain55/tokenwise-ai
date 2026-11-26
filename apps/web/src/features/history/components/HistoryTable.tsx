"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { formatPercent } from "@/lib/format";
import type { HistoryRecord } from "../types";
import { useHistory } from "../useHistory";

type SortOrder = "newest" | "oldest" | "savings";

const COLUMNS = [
  "Date",
  "Model",
  "Original",
  "Optimized",
  "Saved",
  "Comparison",
];

const SORTERS: Record<
  SortOrder,
  (a: HistoryRecord, b: HistoryRecord) => number
> = {
  newest: (a, b) => b.created_at.localeCompare(a.created_at),
  oldest: (a, b) => a.created_at.localeCompare(b.created_at),
  savings: (a, b) => b.saved_tokens - a.saved_tokens,
};

function matches(record: HistoryRecord, term: string) {
  if (!term) return true;
  return [
    record.model,
    new Date(record.created_at).toLocaleString(),
    record.original_text,
    record.optimized_text,
  ].some((value) => value?.toLowerCase().includes(term));
}

export function HistoryTable() {
  const records = useHistory();
  const [search, setSearch] = useState("");
  const [model, setModel] = useState("");
  const [sort, setSort] = useState<SortOrder>("newest");

  const models = useMemo(
    () => [...new Set((records ?? []).map((record) => record.model))],
    [records],
  );

  const visible = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (records ?? [])
      .filter(
        (record) => (!model || record.model === model) && matches(record, term),
      )
      .sort(SORTERS[sort]);
  }, [records, search, model, sort]);

  if (!records) return <p role="status">Loading history…</p>;

  if (!records.length)
    return (
      <div className="activity-card">
        <h2>No history yet</h2>
        <p>Analyze a prompt to record its token counts here.</p>
        <Link href="/optimizer">Open optimizer</Link>
      </div>
    );

  return (
    <>
      <div className="history-controls">
        <label>
          Search history
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Model, date, or saved text"
          />
        </label>
        <label>
          Model
          <select
            value={model}
            onChange={(event) => setModel(event.target.value)}
          >
            <option value="">All models</option>
            {models.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <label>
          Sort
          <select
            value={sort}
            onChange={(event) => setSort(event.target.value as SortOrder)}
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="savings">Most tokens saved</option>
          </select>
        </label>
      </div>

      {visible.length === 0 ? (
        <p role="status">No runs match these filters.</p>
      ) : (
        <div className="history-table-wrapper">
          <table className="history-table">
            <thead>
              <tr>
                {COLUMNS.map((label) => (
                  <th key={label} scope="col">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visible.map((record) => (
                <HistoryRow key={record.id} record={record} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function HistoryRow({ record }: { record: HistoryRecord }) {
  const hasText =
    record.original_text !== undefined && record.optimized_text !== undefined;

  return (
    <tr>
      <td>
        <time dateTime={record.created_at}>
          {new Date(record.created_at).toLocaleString()}
        </time>
      </td>
      <td>{record.model}</td>
      <td>{record.original_tokens}</td>
      <td>{record.optimized_tokens}</td>
      <td>
        {record.saved_tokens} ({formatPercent(record.reduction_percentage)})
      </td>
      <td>
        {hasText ? (
          <details>
            <summary>View prompts</summary>
            <strong>Original</strong>
            <pre className="context-preview">{record.original_text}</pre>
            <strong>Optimized</strong>
            <pre className="context-preview">{record.optimized_text}</pre>
            <Link
              className="text-button"
              href={"/optimizer#" + encodeURIComponent(record.id)}
            >
              Reuse optimized prompt
            </Link>
          </details>
        ) : (
          <span className="muted">Token counts only</span>
        )}
      </td>
    </tr>
  );
}
