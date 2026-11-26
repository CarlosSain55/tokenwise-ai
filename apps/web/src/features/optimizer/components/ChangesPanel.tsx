import { ListChecks } from "lucide-react";
import { Notice, Panel } from "@/components/ui/Panel";
import type { OptimizationResult } from "../types";

/** What the compressor changed, rule by rule. */
export function ChangesPanel({ result }: { result: OptimizationResult }) {
  return (
    <Panel
      kicker={`LEVEL: ${result.level.toUpperCase()}`}
      title="What changed"
      aside={<ListChecks size={22} aria-hidden />}
    >
      {result.changes.length === 0 ? (
        <p className="muted section-gap">
          No changes were applied, so the original prompt is returned.
        </p>
      ) : (
        <ul className="change-list">
          {result.changes.map((change) => (
            <li key={change.rule}>
              <span className="change-count">×{change.count}</span>
              <span>{change.description}</span>
            </li>
          ))}
        </ul>
      )}
      <Notice>{result.warnings.join(" ")}</Notice>
    </Panel>
  );
}
