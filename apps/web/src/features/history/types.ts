export interface HistoryRecord {
  id: string;
  original_text?: string;
  optimized_text?: string;
  created_at: string;
  model: string;
  original_tokens: number;
  optimized_tokens: number;
  saved_tokens: number;
  reduction_percentage: number;
}
