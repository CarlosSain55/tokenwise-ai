"use client";

import { motion } from "motion/react";
import { MetricGrid } from "@/components/ui/MetricGrid";
import { Notice } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { costPerThousandRequests, formatUsd, REQUESTS_BASIS } from "@/lib/cost";
import { formatNumber, formatPercent } from "@/lib/format";
import type { OptimizationResult } from "../types";

/** Measured answer-token reduction (scripts/evaluate_quality.py, docs section 17). */
const CONCISE_ANSWER_SAVINGS = 60;

interface Props {
  result: OptimizationResult;
  /** USD per 1M input tokens for the model, if known. */
  price: number | null;
  pricesAsOf?: string;
  /** Token count of the user's edited version (after undoing some changes). */
  editedTokens: number | null;
}

/** Measured before/after token counts and their cost for one run. */
export function OptimizationResults({
  result,
  price,
  pricesAsOf,
  editedTokens,
}: Props) {
  const before = costPerThousandRequests(result.original_tokens, price);
  const after = costPerThousandRequests(result.optimized_tokens, price);
  const savedCost = before !== null && after !== null ? before - after : null;
  const per = `per ${formatNumber(REQUESTS_BASIS)} requests`;

  return (
    <motion.section
      className="result-stats"
      aria-label="Optimization results"
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0 }}
    >
      <div className="metrics-head">
        <div>
          <div className="light-kicker">ACTUAL MEASUREMENT</div>
          <h2>Optimization results</h2>
        </div>
        <span>
          Measured with {result.model} tokenizer ·{" "}
          {result.language === "ms" ? "Bahasa Melayu" : "English"}
        </span>
      </div>
      <MetricGrid
        metrics={[
          {
            label: "INPUT TOKENS",
            value: formatNumber(result.original_tokens),
            note: before !== null ? `${formatUsd(before)} ${per}` : "Original",
          },
          {
            label: "OPTIMIZED TOKENS",
            value: formatNumber(result.optimized_tokens),
            note:
              after !== null
                ? `${formatUsd(after)} ${per}`
                : "After compression",
          },
          {
            label: "TOKENS SAVED",
            value: formatNumber(result.saved_tokens),
            note:
              savedCost !== null && savedCost > 0
                ? `${formatPercent(
                    result.reduction_percentage,
                  )} · saves ${formatUsd(savedCost)} ${per}`
                : `${formatPercent(result.reduction_percentage)} reduction`,
            highlight: true,
          },
        ]}
      />
      <ProgressBar size="sm" value={result.reduction_percentage} />
      {result.concise_instruction_added && (
        <p className="edited-count" data-testid="concise-note">
          Includes +{formatNumber(result.concise_instruction_tokens)} prompt
          tokens for the concise-answer line. In our tests it made answers about{" "}
          {CONCISE_ANSWER_SAVINGS}% shorter, and answers usually cost far more
          than prompts.
        </p>
      )}
      {editedTokens !== null && (
        <p className="edited-count" role="status" data-testid="edited-count">
          Your edited version: <strong>{formatNumber(editedTokens)}</strong>{" "}
          tokens ({formatNumber(result.original_tokens - editedTokens)} saved
          vs. original).
        </p>
      )}
      <Notice>
        Review the result before using it in another AI system.
        {price !== null &&
          ` Costs use list input prices${
            pricesAsOf ? ` (${pricesAsOf})` : ""
          } and exclude output tokens.`}
      </Notice>
    </motion.section>
  );
}
