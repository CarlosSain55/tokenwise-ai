import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { MetricGrid } from "@/components/ui/MetricGrid";
import { Notice, Panel } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { clampPercent, formatPercent } from "@/lib/format";
import type { ContextSelectionResult } from "../types";

/**
 * Lexical quality signals. These never claim semantic equivalence
 * or guaranteed information retention.
 */
export function QualityDiagnosticsPanel({
  result,
}: {
  result: ContextSelectionResult;
}) {
  const coverage = clampPercent(result.query_term_coverage);

  return (
    <Panel
      kicker="QUALITY EVALUATION"
      title="Quality Diagnostics"
      aside={
        result.review_required ? (
          <AlertTriangle
            size={22}
            className="status-warn"
            aria-label="Review recommended"
          />
        ) : (
          <CheckCircle2
            size={22}
            className="status-ok"
            aria-label="No lexical warning"
          />
        )
      }
    >
      <MetricGrid
        metrics={[
          {
            label: "QUERY TERM COVERAGE",
            value: formatPercent(coverage),
            note: "Lexical overlap only",
          },
          {
            label: "MISSING QUERY TERMS",
            value: result.missing_query_terms.length,
            note: "Terms absent from selected context",
          },
          {
            label: "RELEVANT EXCLUDED BLOCKS",
            value: result.relevant_excluded_indices.length,
            note: "Potentially useful omitted blocks",
          },
        ]}
      />
      <ProgressBar label="Lexical Query Coverage" value={coverage} />

      {result.missing_query_terms.length > 0 && (
        <div className="section-gap">
          <h3>Missing Query Terms</h3>
          <ul className="chip-list">
            {result.missing_query_terms.map((term) => (
              <li key={term}>{term}</li>
            ))}
          </ul>
        </div>
      )}

      {result.relevant_excluded_indices.length > 0 && (
        <div className="section-gap">
          <h3>Relevant Context Requiring Review</h3>
          <p>
            Blocks:{" "}
            {result.relevant_excluded_indices
              .map((index) => index + 1)
              .join(", ")}
          </p>
        </div>
      )}

      <Notice>
        <strong>
          {result.review_required
            ? "Additional review recommended. "
            : "No lexical warning detected. "}
        </strong>
        {result.quality_warnings.join(" ")}
      </Notice>
    </Panel>
  );
}
