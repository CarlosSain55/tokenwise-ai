import { MetricGrid } from "@/components/ui/MetricGrid";
import { Panel } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { formatNumber, formatPercent } from "@/lib/format";
import type { ContextSelectionResult } from "../types";

/** Context-only token savings measured by the backend. */
export function TokenSavingsPanel({
  result,
}: {
  result: ContextSelectionResult;
}) {
  return (
    <Panel
      kicker="RELEVANCE-BASED SELECTION"
      title="Context Savings"
      aside={<span>Measured with {result.model} tokenizer</span>}
    >
      <MetricGrid
        metrics={[
          {
            label: "ORIGINAL CONTEXT",
            value: formatNumber(result.original_context_tokens),
            note: `${
              result.selected_contexts.length + result.excluded_contexts.length
            } blocks`,
          },
          {
            label: "SELECTED CONTEXT",
            value: formatNumber(result.optimized_context_tokens),
            note: `${
              result.selected_contexts.length
            } blocks · budget ${formatNumber(result.token_budget)}`,
          },
          {
            label: "TOKENS SAVED",
            value: formatNumber(result.saved_tokens),
            note: `${formatPercent(result.reduction_percentage)} reduction`,
            highlight: true,
          },
        ]}
      />
      <ProgressBar
        label="Context Token Reduction"
        value={result.reduction_percentage}
      />
    </Panel>
  );
}
