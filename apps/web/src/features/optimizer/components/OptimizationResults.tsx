"use client";

import { motion } from "motion/react";
import { MetricGrid } from "@/components/ui/MetricGrid";
import { Notice } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { formatNumber, formatPercent } from "@/lib/format";
import type { OptimizationResult } from "../types";

/** Measured before/after token counts for a single optimization run. */
export function OptimizationResults({
  result,
}: {
  result: OptimizationResult;
}) {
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
        <span>Measured with {result.model} tokenizer</span>
      </div>
      <MetricGrid
        metrics={[
          {
            label: "INPUT TOKENS",
            value: formatNumber(result.original_tokens),
            note: "Original",
          },
          {
            label: "OPTIMIZED TOKENS",
            value: formatNumber(result.optimized_tokens),
            note: "After exact deduplication",
          },
          {
            label: "TOKENS SAVED",
            value: formatNumber(result.saved_tokens),
            note: `${formatPercent(result.reduction_percentage)} reduction`,
            highlight: true,
          },
        ]}
      />
      <ProgressBar size="sm" value={result.reduction_percentage} />
      <Notice>Review the result before using it in another AI system.</Notice>
    </motion.section>
  );
}
