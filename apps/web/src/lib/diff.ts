/**
 * Word-level diff (Myers' O((N+M)·D) algorithm, as used by `git diff`).
 *
 * Text is split into words and whitespace runs, so the joined pieces always
 * reproduce the input exactly. Consecutive edits are grouped into "change" hunks
 * that the UI lets users keep or undo one by one.
 */

export type DiffPart =
  | { type: "equal"; text: string }
  | { type: "change"; removed: string; added: string };

/** Above this many pieces the diff is skipped (the UI shows plain text). */
export const MAX_DIFF_PIECES = 20_000;

export function splitPieces(text: string): string[] {
  return text.split(/(\s+)/).filter((piece) => piece !== "");
}

type Op = "equal" | "delete" | "insert";

function myers(a: string[], b: string[]): Op[] {
  const n = a.length;
  const m = b.length;
  const max = n + m;
  const offset = max + 1;
  const v = new Int32Array(2 * max + 3);
  const trace: Int32Array[] = [];

  for (let d = 0; d <= max; d++) {
    // Snapshot the band [-(d+1), d+1] before this step, for backtracking.
    trace.push(v.slice(offset - d - 1, offset + d + 2));
    for (let k = -d; k <= d; k += 2) {
      let x =
        k === -d || (k !== d && v[offset + k - 1] < v[offset + k + 1])
          ? v[offset + k + 1]
          : v[offset + k - 1] + 1;
      let y = x - k;
      while (x < n && y < m && a[x] === b[y]) {
        x++;
        y++;
      }
      v[offset + k] = x;
      if (x >= n && y >= m) return backtrack(trace, n, m);
    }
  }
  return [];
}

function backtrack(trace: Int32Array[], n: number, m: number): Op[] {
  const ops: Op[] = [];
  let x = n;
  let y = m;
  for (let d = trace.length - 1; d >= 0; d--) {
    const band = trace[d];
    const get = (k: number) => band[k + d + 1];
    const k = x - y;
    const prevK =
      k === -d || (k !== d && get(k - 1) < get(k + 1)) ? k + 1 : k - 1;
    const prevX = d === 0 ? 0 : get(prevK);
    const prevY = prevX - prevK;
    while (x > prevX && y > prevY) {
      ops.push("equal");
      x--;
      y--;
    }
    if (d > 0) {
      ops.push(x === prevX ? "insert" : "delete");
      x = prevX;
      y = prevY;
    }
  }
  return ops.reverse();
}

/** Diff two texts into equal runs and change hunks. Returns null if too large. */
export function diffWords(before: string, after: string): DiffPart[] | null {
  const a = splitPieces(before);
  const b = splitPieces(after);
  if (a.length + b.length > MAX_DIFF_PIECES) return null;

  const parts: DiffPart[] = [];
  let i = 0;
  let j = 0;
  let removed = "";
  let added = "";
  const flush = () => {
    if (removed || added) parts.push({ type: "change", removed, added });
    removed = "";
    added = "";
  };

  for (const op of myers(a, b)) {
    if (op === "equal") {
      flush();
      const last = parts[parts.length - 1];
      if (last?.type === "equal") last.text += a[i];
      else parts.push({ type: "equal", text: a[i] });
      i++;
      j++;
    } else if (op === "delete") {
      removed += a[i++];
    } else {
      added += b[j++];
    }
  }
  flush();
  return mergeAcrossWhitespace(parts);
}

/**
 * Join change hunks separated only by whitespace into one hunk.
 *
 * Spaces always "match", so an inserted or deleted phrase would otherwise be split
 * into one hunk per word, and undoing it would take a click per word. The joined
 * hunk keeps the whitespace on both sides, so the rebuilt texts are unchanged.
 */
function mergeAcrossWhitespace(parts: DiffPart[]): DiffPart[] {
  const merged: DiffPart[] = [];
  for (let k = 0; k < parts.length; k++) {
    const part = parts[k];
    const previous = merged[merged.length - 1];
    const next = parts[k + 1];
    if (
      part.type === "equal" &&
      !part.text.trim() &&
      previous?.type === "change" &&
      next?.type === "change"
    ) {
      merged[merged.length - 1] = {
        type: "change",
        removed: previous.removed + part.text + next.removed,
        added: previous.added + part.text + next.added,
      };
      k++; // `next` is consumed
      continue;
    }
    if (part.type === "change" && previous?.type === "change") {
      previous.removed += part.removed;
      previous.added += part.added;
      continue;
    }
    merged.push({ ...part });
  }
  return merged;
}

/** Rebuild text, using the original wording for hunks whose index is in `reverted`. */
export function applyDiff(
  parts: DiffPart[],
  reverted: ReadonlySet<number>,
): string {
  return parts
    .map((part, index) =>
      part.type === "equal"
        ? part.text
        : reverted.has(index)
        ? part.removed
        : part.added,
    )
    .join("");
}

/** True when a hunk only changes whitespace (shown subtly in the UI). */
export function isWhitespaceOnly(part: DiffPart): boolean {
  return part.type === "change" && !part.removed.trim() && !part.added.trim();
}
