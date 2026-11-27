/**
 * Browser-local run history (localStorage) for guests. The API never stores prompts
 * for guests. Token counts are always saved; prompt text only when the user opts in.
 */
import { randomId } from "@/lib/id";
import type { OptimizationResult } from "../optimizer/types";
import type { HistoryRecord } from "./types";

const STORAGE_KEY = "tokenwise:history:v1";
export const MAX_RECORDS = 20;

export function isHistoryRecord(item: unknown): item is HistoryRecord {
  if (typeof item !== "object" || item === null) return false;
  const r = item as Record<string, unknown>;
  const optionalString = (value: unknown) =>
    value === undefined || value === null || typeof value === "string";
  const finite = (value: unknown) =>
    typeof value === "number" && Number.isFinite(value);

  return (
    typeof r.id === "string" &&
    typeof r.model === "string" &&
    typeof r.created_at === "string" &&
    Number.isFinite(Date.parse(r.created_at)) &&
    optionalString(r.original_text) &&
    optionalString(r.optimized_text) &&
    optionalString(r.level) &&
    finite(r.original_tokens) &&
    finite(r.optimized_tokens) &&
    finite(r.saved_tokens) &&
    finite(r.reduction_percentage)
  );
}

function write(records: HistoryRecord[]): boolean {
  try {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify(records.slice(0, MAX_RECORDS)),
    );
    return true;
  } catch {
    return false;
  }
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

/** Build a history record from an analysis result. */
export function toRecord(
  result: OptimizationResult,
  savePromptText: boolean,
  id: string = randomId(),
): HistoryRecord {
  return {
    id,
    created_at: new Date().toISOString(),
    model: result.model,
    level: result.level,
    original_tokens: result.original_tokens,
    optimized_tokens: result.optimized_tokens,
    saved_tokens: result.saved_tokens,
    reduction_percentage: result.reduction_percentage,
    ...(savePromptText && {
      original_text: result.original_text,
      optimized_text: result.optimized_text,
    }),
  };
}

/** Record a run locally. Returns false when the browser refuses storage. */
export function saveHistory(
  result: OptimizationResult,
  savePromptText = false,
): boolean {
  if (typeof window === "undefined") return false;
  return write([toRecord(result, savePromptText), ...loadHistory()]);
}

export function removeLocal(id: string): boolean {
  return write(loadHistory().filter((record) => record.id !== id));
}

export function clearLocal(): boolean {
  if (typeof window === "undefined") return false;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
    return true;
  } catch {
    return false;
  }
}
