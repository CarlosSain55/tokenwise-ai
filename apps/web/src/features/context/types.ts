/** Mirrors apps/api/app/features/context/schemas.py. */
import type { ModelChoice } from "@/lib/models";

/** Separator line used to split context blocks in the editor. */
export const BLOCK_SEPARATOR = /\r?\n---\r?\n/;
export const MAX_TOKEN_BUDGET = 8192;

export type RankingMode = "auto" | "lexical" | "hybrid";

export interface ContextItem {
  index: number;
  text: string;
  bm25_score: number;
  /** Cosine similarity to the query (hybrid ranking only). */
  semantic_score: number | null;
  /** Combined score used for ordering. */
  score: number;
}

export interface ContextSelectionRequest {
  query: string;
  contexts: string[];
  model: ModelChoice;
  token_budget: number;
  mandatory_indices?: number[];
  ranking?: RankingMode;
}

export interface ContextSelectionResult {
  selection_status: "selected" | "no_fit" | "no_relevance";
  ranking_method: "lexical" | "hybrid";
  model: string;
  query: string;
  token_budget: number;

  // Context-only measurements.
  original_context_tokens: number;
  optimized_context_tokens: number;
  saved_tokens: number;
  reduction_percentage: number;
  used_tokens: number;
  selected_text: string;

  // Complete prompt measurements (query + context).
  optimized_prompt: string;
  original_prompt_tokens: number;
  optimized_prompt_tokens: number;
  prompt_tokens_saved: number;
  prompt_reduction_percentage: number;

  selected_contexts: ContextItem[];
  excluded_contexts: ContextItem[];
  warnings: string[];

  // Lexical quality diagnostics.
  query_term_coverage: number;
  missing_query_terms: string[];
  relevant_excluded_indices: number[];
  review_required: boolean;
  quality_warnings: string[];
}
