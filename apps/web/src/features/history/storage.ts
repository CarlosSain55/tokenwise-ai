/**
 * Browser-local run history (localStorage). The API never stores prompts.
 * Token counts are always saved; prompt text only when the user opts in per run.
 */
import type { OptimizationResult } from "../optimizer/types";
import type { HistoryRecord } from "./types";

const STORAGE_KEY = "tokenwise:history:v1";
export const MAX_RECORDS = 20;

function isHistoryRecord(item: unknown): item is HistoryRecord {
  if (typeof item !== "object" || item === null) return false;
  const r = item as Record<string, unknown>;
  const optionalString = (value: unknown) =>
    value === undefined || typeof value === "string";

  return (
    typeof r.id === "string" &&
    typeof r.model === "string" &&
    typeof r.created_at === "string" &&
    Number.isFinite(Date.parse(r.created_at)) &&
    optionalString(r.original_text) &&
    optionalString(r.optimized_text) &&
    typeof r.original_tokens === "number" &&
    typeof r.optimized_tokens === "number" &&
    typeof r.saved_tokens === "number" &&
    typeof r.reduction_percentage === "number"
  );
}

/** Read locally retained runs, newest first. Invalid entries are ignored. */
export function loadHistory(): HistoryRecord[] {
  if (typeof window === "undefined") return [];

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const records: unknown = JSON.parse(raw);
    if (!Array.isArray(records)) return [];
    return records.filter(isHistoryRecord).slice(0, MAX_RECORDS);
  } catch {
    return [];
  }
}

/** Record a run. Returns false when the browser refuses storage. */
export function saveHistory(
  result: OptimizationResult,
  savePromptText = false,
): boolean {
  if (typeof window === "undefined") return false;

  try {
    const record: HistoryRecord = {
      id: crypto.randomUUID(),
      ...(savePromptText && {
        original_text: result.original_text,
        optimized_text: result.optimized_text,
      }),
      created_at: new Date().toISOString(),
      model: result.model,
      original_tokens: result.original_tokens,
      optimized_tokens: result.optimized_tokens,
      saved_tokens: result.saved_tokens,
      reduction_percentage: result.reduction_percentage,
    };

    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify([record, ...loadHistory()].slice(0, MAX_RECORDS)),
    );
    return true;
  } catch {
    return false;
  }
}
