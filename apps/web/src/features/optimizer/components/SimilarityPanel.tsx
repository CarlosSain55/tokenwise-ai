import { AlertTriangle, ScanSearch } from "lucide-react";
import { Notice, Panel } from "@/components/ui/Panel";
import { ProgressBar } from "@/components/ui/ProgressBar";
import type { SimilarityFinding } from "../types";

const METHOD_LABEL: Record<SimilarityFinding["method"], string> = {
  lexical: "shared words",
  semantic: "similar meaning",
};

/**
 * Advisory similarity findings. Nothing here is removed automatically:
 * similar wording (or even similar embeddings) does not prove equal meaning.
 */
export function SimilarityPanel({ matches }: { matches: SimilarityFinding[] }) {
  return (
    <Panel
      kicker="REDUNDANCY HINTS"
      title="Similar lines to review"
      aside={<ScanSearch size={22} aria-hidden />}
    >
      {matches.length === 0 ? (
        <p className="muted section-gap">
          No similar line pairs detected in the optimized prompt.
        </p>
      ) : (
        <ul className="similarity-list">
          {matches.map((match) => (
            <li
              key={`${match.first_line}-${match.second_line}`}
              className="inset-card"
            >
              <ProgressBar
                size="sm"
                label={`Line ${match.first_line} ↔ Line ${
                  match.second_line
                } · ${METHOD_LABEL[match.method]}`}
                value={match.score * 100}
              />
              {match.opposite_meaning_risk && (
                <p className="risk-note">
                  <AlertTriangle size={14} aria-hidden /> One line negates the
                  other. They may mean opposite things; keep both.
                </p>
              )}
            </li>
          ))}
        </ul>
      )}

      <Notice>
        These are suggestions only. Merge lines yourself if they really say the
        same thing.
      </Notice>
    </Panel>
  );
}
