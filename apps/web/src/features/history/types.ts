export interface HistoryRecord {
  /** Local records use a UUID; account records use the server id as a string. */
  id: string;
  created_at: string;
  model: string;
  level?: string | null;
  original_tokens: number;
  optimized_tokens: number;
  saved_tokens: number;
  reduction_percentage: number;
  /** Present only when the user opted in to save text for that run. */
  original_text?: string | null;
  optimized_text?: string | null;
}

export type HistorySource = "local" | "account";
