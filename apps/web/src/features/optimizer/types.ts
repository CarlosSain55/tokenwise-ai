/** Mirrors apps/api/app/features/optimization/schemas.py. */
import type { CompressionLevel, ModelChoice } from "@/lib/models";

export interface OptimizationRequest {
  prompt: string;
  model: ModelChoice;
  level: CompressionLevel;
  /** Append a short "answer concisely" instruction (skipped if a length is already set). */
  concise_answer?: boolean;
}

export interface AppliedChange {
  rule: string;
  description: string;
  count: number;
}

export interface OptimizationResult {
  original_text: string;
  optimized_text: string;
  original_tokens: number;
  optimized_tokens: number;
  saved_tokens: number;
  reduction_percentage: number;
  removed_lines: number;
  model: string;
  level: CompressionLevel;
  strategy: string;
  changes: AppliedChange[];
  concise_instruction_added: boolean;
  concise_instruction_tokens: number;
  warnings: string[];
  similarity_matches: SimilarityFinding[];
  /** BM25 relevance of each sentence to the instruction; null when < 2 sentences. */
  relevance?: RelevanceAnalysis | null;
}

export type SentenceRole =
  | "instruction"
  | "constraint"
  | "related"
  | "low_relevance";

export interface SentenceRelevance {
  /** 1-based line in the optimized text. */
  line: number;
  text: string;
  role: SentenceRole;
  reason:
    | "instruction"
    | "constraint"
    | "shared_words"
    | "similar_meaning"
    | "continues_topic"
    | "none";
  bm25_score: number;
  semantic_score: number | null;
}

/** Which sentences serve the main instruction. Nothing is removed automatically. */
export interface RelevanceAnalysis {
  instruction: string;
  method: "lexical" | "hybrid";
  sentences: SentenceRelevance[];
  low_relevance_count: number;
}

/** Potential redundancy detected without removing content (1-based lines). */
export interface SimilarityFinding {
  first_line: number;
  second_line: number;
  score: number;
  method: "lexical" | "semantic";
  /** One line negates and the other does not: they may mean opposite things. */
  opposite_meaning_risk: boolean;
}

export const LEVEL_DESCRIPTIONS: Record<CompressionLevel, string> = {
  safe: "Whitespace and immediately repeated lines only",
  balanced: "Also repeated lines/sentences and filler or wordy phrases",
  aggressive: "Also near-duplicate lines and **bold** markers",
};
