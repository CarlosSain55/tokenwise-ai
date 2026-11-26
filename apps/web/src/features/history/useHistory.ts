"use client";

import { useEffect, useState } from "react";
import { loadHistory } from "./storage";
import type { HistoryRecord } from "./types";

/** Local history records; `null` until loaded on the client (avoids hydration mismatch). */
export function useHistory(): HistoryRecord[] | null {
  const [records, setRecords] = useState<HistoryRecord[] | null>(null);

  useEffect(() => {
    // localStorage is only available after mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setRecords(loadHistory());
  }, []);

  return records;
}
