"use client";

/**
 * One history interface for the UI: browser storage for guests, the server for
 * signed-in users. Waits for the sign-in state before loading, so a signed-in user
 * never briefly sees (or writes to) guest history.
 */
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/lib/session";
import type { OptimizationResult } from "../optimizer/types";
import {
  clearAccountHistory,
  deleteAccountRun,
  fetchAccountHistory,
  saveAccountRuns,
} from "./account";
import {
  clearLocal,
  loadHistory,
  removeLocal,
  saveHistory,
  toRecord,
} from "./storage";
import type { HistoryRecord, HistorySource } from "./types";

export interface HistoryState {
  /** null while loading. */
  records: HistoryRecord[] | null;
  source: HistorySource;
  error: string | null;
  /** Guest runs still in this browser that can be imported into the account. */
  localCount: number;
  reload: () => Promise<void>;
  remove: (id: string) => Promise<void>;
  clear: () => Promise<void>;
  importLocal: () => Promise<void>;
}

export function useHistory(): HistoryState {
  const { status } = useAuth();
  const signedIn = status === "authenticated";
  const ready = status !== "loading";
  const source: HistorySource = signedIn ? "account" : "local";

  const [records, setRecords] = useState<HistoryRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [localCount, setLocalCount] = useState(0);

  const reload = useCallback(async () => {
    const local = loadHistory();
    setLocalCount(signedIn ? local.length : 0);
    if (!signedIn) {
      setRecords(local);
      setError(null);
      return;
    }
    try {
      setRecords(await fetchAccountHistory());
      setError(null);
    } catch (cause) {
      setRecords([]);
      setError(
        cause instanceof Error ? cause.message : "Could not load history.",
      );
    }
  }, [signedIn]);

  useEffect(() => {
    if (!ready) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- load after sign-in state is known
    void reload();
  }, [ready, reload]);

  const remove = useCallback(
    async (id: string) => {
      try {
        if (signedIn) await deleteAccountRun(id);
        else removeLocal(id);
        setRecords((current) => current?.filter((r) => r.id !== id) ?? null);
      } catch (cause) {
        setError(
          cause instanceof Error ? cause.message : "Could not delete the run.",
        );
      }
    },
    [signedIn],
  );

  const clear = useCallback(async () => {
    try {
      if (signedIn) await clearAccountHistory();
      else clearLocal();
      setRecords([]);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Could not clear history.",
      );
    }
  }, [signedIn]);

  const importLocal = useCallback(async () => {
    if (!signedIn) return;
    const local = loadHistory();
    if (!local.length) return;
    try {
      // Oldest first, so the newest stays on top after import.
      await saveAccountRuns([...local].reverse());
      clearLocal();
      await reload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Import failed.");
    }
  }, [signedIn, reload]);

  return {
    records,
    source,
    error,
    localCount,
    reload,
    remove,
    clear,
    importLocal,
  };
}

/**
 * Save one optimizer run to the right place. Signed-in users fall back to the
 * browser if the server is unreachable, so a run is never silently lost.
 */
export async function recordRun(
  result: OptimizationResult,
  savePromptText: boolean,
  signedIn: boolean,
): Promise<{ saved: boolean; where: HistorySource }> {
  if (signedIn) {
    try {
      await saveAccountRuns([toRecord(result, savePromptText)]);
      return { saved: true, where: "account" };
    } catch {
      return { saved: saveHistory(result, savePromptText), where: "local" };
    }
  }
  return { saved: saveHistory(result, savePromptText), where: "local" };
}

/** Find a run with saved text (for "Reuse optimized prompt"). */
export async function findRun(
  id: string,
  signedIn: boolean,
): Promise<HistoryRecord | undefined> {
  const local = loadHistory().find((record) => record.id === id);
  if (local || !signedIn) return local;
  try {
    return (await fetchAccountHistory(500)).find((record) => record.id === id);
  } catch {
    return undefined;
  }
}
