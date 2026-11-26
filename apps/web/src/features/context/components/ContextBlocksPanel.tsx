"use client";

import { Notice, Panel } from "@/components/ui/Panel";
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard";
import type { ContextItem, ContextSelectionResult } from "../types";

function BlockLabel({ item }: { item: ContextItem }) {
  return (
    <>
      <strong>Block {item.index + 1}</strong>
      <span className="bm25-score">
        words {item.bm25_score.toFixed(2)}
        {item.semantic_score !== null &&
          ` · meaning ${Math.round(item.semantic_score * 100)}%`}
      </span>
    </>
  );
}

/** Per-block breakdown of what was kept and what was left out. */
export function ContextBlocksPanel({
  result,
}: {
  result: ContextSelectionResult;
}) {
  const { copied, failed, copy } = useCopyToClipboard();
  const emptyMessage =
    result.selection_status === "no_fit"
      ? "Relevant blocks exceed this budget. Raise it to include context."
      : "No blocks share terms with this query. Revise the query or mark essential blocks as mandatory.";

  return (
    <Panel
      kicker={`BLOCK BREAKDOWN · ${
        result.ranking_method === "hybrid" ? "MEANING + WORDS" : "WORD MATCH"
      } RANKING`}
      title="Selected & Excluded Blocks"
    >
      {result.selected_contexts.length === 0 ? (
        <p className="muted section-gap">{emptyMessage}</p>
      ) : (
        <div className="section-gap">
          <h3>Selected ({result.selected_contexts.length})</h3>
          <ul className="block-list">
            {result.selected_contexts.map((item) => (
              <li key={item.index}>
                <details>
                  <summary>
                    <BlockLabel item={item} />
                  </summary>
                  <p className="block-text">{item.text}</p>
                </details>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className="text-button"
            onClick={() => void copy(result.selected_text)}
          >
            {copied ? "Copied!" : "Copy selected context only"}
          </button>
          {failed && (
            <p role="alert" className="error-text">
              Could not copy the context automatically.
            </p>
          )}
        </div>
      )}

      {result.excluded_contexts.length > 0 && (
        <div className="section-gap">
          <h3>
            Excluded ({result.excluded_contexts.length}) — review before use
          </h3>
          <ul className="block-list">
            {result.excluded_contexts.map((item) => (
              <li
                key={item.index}
                className={
                  result.relevant_excluded_indices.includes(item.index)
                    ? "block-flagged"
                    : undefined
                }
              >
                <details>
                  <summary>
                    <BlockLabel item={item} />
                  </summary>
                  <p className="block-text">{item.text}</p>
                </details>
              </li>
            ))}
          </ul>
        </div>
      )}

      <Notice>{result.warnings.join(" ")}</Notice>
    </Panel>
  );
}
