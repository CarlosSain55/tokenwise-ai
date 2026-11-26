"use client";

import { Check, Copy } from "lucide-react";
import { MetricGrid } from "@/components/ui/MetricGrid";
import { Notice, Panel } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard";
import { formatNumber, formatPercent } from "@/lib/format";
import type { ContextSelectionResult } from "../types";

/** Complete-prompt measurements and a copyable final prompt. */
export function FinalPromptPanel({
  result,
}: {
  result: ContextSelectionResult;
}) {
  const { copied, failed, copy } = useCopyToClipboard();

  return (
    <Panel
      kicker="FINAL PROMPT COMPOSER"
      title="Final Optimized Prompt"
      aside={<span>Measured with {result.model} tokenizer</span>}
    >
      <MetricGrid
        metrics={[
          {
            label: "ORIGINAL PROMPT",
            value: formatNumber(result.original_prompt_tokens),
            note: "Query + all context",
          },
          {
            label: "OPTIMIZED PROMPT",
            value: formatNumber(result.optimized_prompt_tokens),
            note: "Query + selected context",
          },
          {
            label: "TOKENS SAVED",
            value: formatNumber(result.prompt_tokens_saved),
            note: `${formatPercent(
              result.prompt_reduction_percentage,
            )} reduction`,
            highlight: true,
          },
        ]}
      />
      <ProgressBar
        label="Complete Prompt Reduction"
        value={result.prompt_reduction_percentage}
      />

      <div className="section-gap">
        <h3>Ready-to-Copy Prompt</h3>
        <pre className="context-preview">{result.optimized_prompt}</pre>
        <button
          type="button"
          className="optimize-button"
          onClick={() => void copy(result.optimized_prompt)}
        >
          {copied ? <Check size={17} /> : <Copy size={17} />}
          {copied ? "Copied!" : "Copy Optimized Prompt"}
        </button>
        {failed && (
          <p role="alert" className="error-text">
            Could not copy automatically. Select and copy the text above.
          </p>
        )}
      </div>

      <Notice>
        These measurements cover the composed prompt text. Model API message
        overhead is not included. Review excluded context before using this
        prompt.
      </Notice>
    </Panel>
  );
}
