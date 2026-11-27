"use client";

import { isWhitespaceOnly, type DiffPart } from "@/lib/diff";

/**
 * Deleted text is shown inline, so its line breaks must not break the layout:
 * the view keeps the final text's line structure and marks removed breaks with ↵.
 */
function inlineRemoved(text: string): string {
  return text.replace(/\r?\n/g, "↵").replace(/[ \t]{2,}/g, " ");
}

interface DiffViewProps {
  parts: DiffPart[];
  reverted: ReadonlySet<number>;
  onToggle: (index: number) => void;
}

/**
 * Inline diff: removed text struck through in red, new text in green.
 * Each change can be clicked (or focused and activated with Enter/Space) to undo it.
 *
 * Changes are inline <span role="button"> elements, not <button>s: browsers always
 * lay out a <button> as one box, so line breaks inside a change (e.g. an added line)
 * could not flow with the text and the change appeared glued to the line above.
 */
export function DiffView({ parts, reverted, onToggle }: DiffViewProps) {
  return (
    <div className="result-text diff-view" data-testid="diff-view">
      {parts.map((part, index) => {
        if (part.type === "equal") return <span key={index}>{part.text}</span>;
        const undone = reverted.has(index);
        const subtle = isWhitespaceOnly(part);
        const label = undone
          ? "Change undone. Click to apply it again."
          : `Click to undo: ${
              part.removed.trim() ? `restore “${part.removed.trim()}”` : ""
            }${part.removed.trim() && part.added.trim() ? " and " : ""}${
              part.added.trim() ? `remove “${part.added.trim()}”` : ""
            }${subtle ? "restore spacing" : ""}`;
        return (
          <span
            key={index}
            role="button"
            tabIndex={0}
            className={`diff-hunk${undone ? " undone" : ""}${
              subtle ? " subtle" : ""
            }`}
            onClick={() => onToggle(index)}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                onToggle(index);
              }
            }}
            title={label}
            aria-label={label}
            aria-pressed={undone}
          >
            {undone ? (
              <span className="diff-restored">{part.removed}</span>
            ) : (
              <>
                {part.removed && (
                  <del>{subtle ? "·" : inlineRemoved(part.removed)}</del>
                )}
                {part.added && <ins>{part.added}</ins>}
              </>
            )}
          </span>
        );
      })}
    </div>
  );
}
