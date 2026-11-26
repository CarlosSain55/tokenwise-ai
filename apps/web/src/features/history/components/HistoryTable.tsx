"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { CloudUpload, Trash2 } from "lucide-react";
import { formatPercent } from "@/lib/format";
import { useAuth } from "@/lib/session";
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
  "",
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
  const { enabled, status } = useAuth();
  const { records, source, error, localCount, remove, clear, importLocal } =
    useHistory();
  const [search, setSearch] = useState("");
  const [model, setModel] = useState("");
  const [sort, setSort] = useState<SortOrder>("newest");
  const [confirmClear, setConfirmClear] = useState(false);
  const [importing, setImporting] = useState(false);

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

  const banner =
    source === "account" ? (
      <p className="history-source">
        Saved to your account — available on any device.
      </p>
    ) : (
      <p className="history-source">
        Saved in this browser only (latest 20 runs).
        {enabled && status === "unauthenticated" && (
          <>
            {" "}
            <Link href="/signin?callbackUrl=/history">Sign in</Link> to keep
            your history on any device.
          </>
        )}
      </p>
    );

  const importBanner = localCount > 0 && source === "account" && (
    <div className="import-banner" role="status">
      <CloudUpload size={18} aria-hidden />
      <span>
        {localCount} run(s) from before you signed in are saved in this browser.
      </span>
      <button
        type="button"
        className="optimize-button"
        disabled={importing}
        onClick={async () => {
          setImporting(true);
          await importLocal();
          setImporting(false);
        }}
      >
        {importing ? "Importing…" : "Import to my account"}
      </button>
    </div>
  );

  if (!records)
    return (
      <p role="status" aria-busy="true">
        Loading history…
      </p>
    );

  if (!records.length)
    return (
      <>
        {banner}
        {importBanner}
        {error && (
          <p role="alert" className="error-banner">
            {error}
          </p>
        )}
        <div className="activity-card">
          <h2>No history yet</h2>
          <p>Analyze a prompt to record its token counts here.</p>
          <Link href="/optimizer">Open optimizer</Link>
        </div>
      </>
    );

  return (
    <>
      {banner}
      {importBanner}
      {error && (
        <p role="alert" className="error-banner">
          {error}
        </p>
      )}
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
        <div className="history-clear">
          {confirmClear ? (
            <>
              <span>Delete all {records.length} runs?</span>
              <button
                type="button"
                className="danger-button"
                onClick={async () => {
                  await clear();
                  setConfirmClear(false);
                }}
              >
                Yes, delete all
              </button>
              <button
                type="button"
                className="text-button"
                onClick={() => setConfirmClear(false)}
              >
                Cancel
              </button>
            </>
          ) : (
            <button
              type="button"
              className="text-button"
              onClick={() => setConfirmClear(true)}
            >
              <Trash2 size={14} aria-hidden /> Clear history
            </button>
          )}
        </div>
      </div>

      {visible.length === 0 ? (
        <p role="status">No runs match these filters.</p>
      ) : (
        <div className="history-table-wrapper">
          <table className="history-table">
            <thead>
              <tr>
                {COLUMNS.map((label, index) => (
                  <th key={label || index} scope="col">
                    {label || <span className="visually-hidden">Actions</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visible.map((record) => (
                <HistoryRow
                  key={record.id}
                  record={record}
                  onDelete={() => remove(record.id)}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function HistoryRow({
  record,
  onDelete,
}: {
  record: HistoryRecord;
  onDelete: () => void;
}) {
  const hasText =
    typeof record.original_text === "string" &&
    typeof record.optimized_text === "string";

  return (
    <tr>
      <td>
        <time dateTime={record.created_at}>
          {new Date(record.created_at).toLocaleString()}
        </time>
      </td>
      <td>
        {record.model}
        {record.level && <span className="muted"> · {record.level}</span>}
      </td>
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
      <td>
        <button
          type="button"
          className="icon-button"
          onClick={onDelete}
          aria-label={`Delete run from ${new Date(
            record.created_at,
          ).toLocaleString()}`}
          title="Delete this run"
        >
          <Trash2 size={15} aria-hidden />
        </button>
      </td>
    </tr>
  );
}
