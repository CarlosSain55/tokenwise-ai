import { describe, expect, it } from "vitest";
import { applyDiff, diffWords, isWhitespaceOnly, splitPieces } from "../diff";

function allChanges(parts: NonNullable<ReturnType<typeof diffWords>>) {
  return new Set(parts.flatMap((p, i) => (p.type === "change" ? [i] : [])));
}

describe("diffWords", () => {
  it("splitPieces reproduces the input exactly", () => {
    const text = "  Hello,\n\nworld!\tTabs  and   spaces ";
    expect(splitPieces(text).join("")).toBe(text);
  });

  it("finds a removed word", () => {
    const parts = diffWords("Please explain recursion.", "Explain recursion.")!;
    expect(parts.some((p) => p.type === "change")).toBe(true);
    expect(applyDiff(parts, new Set())).toBe("Explain recursion.");
    expect(applyDiff(parts, allChanges(parts))).toBe(
      "Please explain recursion.",
    );
  });

  it("identical texts produce no changes", () => {
    const parts = diffWords("same text", "same text")!;
    expect(parts).toEqual([{ type: "equal", text: "same text" }]);
  });

  it("handles empty inputs", () => {
    expect(applyDiff(diffWords("", "abc")!, new Set())).toBe("abc");
    expect(applyDiff(diffWords("abc", "")!, new Set())).toBe("");
  });

  it("property: applying gives 'after', undoing everything gives 'before'", () => {
    const words = ["a", "b", "c", "please", "the", " ", "  ", "\n", "x."];
    let seed = 7;
    const rand = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
    const randomText = () =>
      Array.from(
        { length: Math.floor(rand() * 30) },
        () => words[Math.floor(rand() * words.length)],
      ).join("");

    for (let i = 0; i < 300; i++) {
      const before = randomText();
      const after = randomText();
      const parts = diffWords(before, after)!;
      expect(applyDiff(parts, new Set())).toBe(after);
      expect(applyDiff(parts, allChanges(parts))).toBe(before);
    }
  });

  it("undoing a single hunk restores only that hunk", () => {
    const parts = diffWords("Please write tests. Thank you!", "Write tests.")!;
    const first = parts.findIndex((p) => p.type === "change");
    const text = applyDiff(parts, new Set([first]));
    expect(text).not.toBe("Write tests.");
    expect(text.length).toBeGreaterThan("Write tests.".length);
  });

  it("an added sentence is one undoable hunk, not one per word", () => {
    const before = "Write tests.";
    const after = "Write tests.\n\nAnswer concisely: only what was asked.";
    const parts = diffWords(before, after)!;
    const changes = parts.filter((p) => p.type === "change");
    expect(changes).toHaveLength(1);
    expect(applyDiff(parts, allChanges(parts))).toBe(before);
  });

  it("a deleted phrase is one hunk", () => {
    const parts = diffWords(
      "Could you please help me write code?",
      "Help me write code?",
    )!;
    expect(parts.filter((p) => p.type === "change")).toHaveLength(1);
  });

  it("returns null for huge inputs", () => {
    const big = "word ".repeat(15_000);
    expect(diffWords(big, big + "x")).toBeNull();
  });

  it("detects whitespace-only hunks", () => {
    const parts = diffWords("a   b", "a b")!;
    expect(
      parts.filter((p) => p.type === "change").every(isWhitespaceOnly),
    ).toBe(true);
  });
});
