/** History stored on the server for signed-in users (/api/v1/me/history). */
import { deleteJson, getJson, postJson } from "@/lib/api";
import type { HistoryRecord } from "./types";

interface ServerRun extends Omit<HistoryRecord, "id"> {
  id: number;
}

const toRecord = (run: ServerRun): HistoryRecord => ({
  ...run,
  id: String(run.id),
});

export async function fetchAccountHistory(
  limit = 100,
): Promise<HistoryRecord[]> {
  const runs = await getJson<ServerRun[]>(`/api/v1/me/history?limit=${limit}`);
  return runs.map(toRecord);
}

/** Save runs (max 50 per call). `created_at` is kept when importing old runs. */
export async function saveAccountRuns(
  records: HistoryRecord[],
): Promise<HistoryRecord[]> {
  const saved: HistoryRecord[] = [];
  for (let i = 0; i < records.length; i += 50) {
    const runs = records.slice(i, i + 50).map((record) => ({
      model: record.model,
      level: record.level ?? null,
      original_tokens: record.original_tokens,
      optimized_tokens: record.optimized_tokens,
      saved_tokens: record.saved_tokens,
      reduction_percentage: record.reduction_percentage,
      original_text: record.original_text ?? null,
      optimized_text: record.optimized_text ?? null,
      created_at: record.created_at,
    }));
    const result = await postJson<ServerRun[]>("/api/v1/me/history", { runs });
    saved.push(...result.map(toRecord));
  }
  return saved;
}

export function deleteAccountRun(id: string): Promise<void> {
  return deleteJson(`/api/v1/me/history/${encodeURIComponent(id)}`);
}

export function clearAccountHistory(): Promise<void> {
  return deleteJson("/api/v1/me/history");
}
