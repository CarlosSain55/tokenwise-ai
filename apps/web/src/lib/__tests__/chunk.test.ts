import { describe, expect, it } from "vitest";
import { chunkText } from "../chunk";

describe("chunkText", () => {
  it("splits paragraphs and merges short ones up to the limit", () => {
    const text = "One.\n\nTwo.\n\nThree.";
    expect(chunkText(text, 1000)).toEqual(["One.\n\nTwo.\n\nThree."]);
    expect(chunkText(text, 6)).toEqual(["One.", "Two.", "Three."]);
  });

  it("keeps a heading with the paragraph after it", () => {
    const chunks = chunkText(
      "# Setup\n\nInstall Python.\n\n# Usage\n\nRun it.",
      30,
    );
    expect(chunks).toEqual(["# Setup\nInstall Python.", "# Usage\nRun it."]);
  });

  it("splits a long paragraph at sentence ends and never exceeds the limit much", () => {
    const sentence = "This is a sentence about tokens. ";
    const chunks = chunkText(sentence.repeat(40), 200);
    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) expect(chunk.length).toBeLessThanOrEqual(200);
  });

  it("cuts a giant word-only paragraph at spaces", () => {
    const chunks = chunkText("word ".repeat(500), 100);
    for (const chunk of chunks) expect(chunk.length).toBeLessThanOrEqual(100);
    expect(chunks.join(" ").split(/\s+/).filter(Boolean)).toHaveLength(500);
  });

  it("never produces a block containing the separator line", () => {
    const chunks = chunkText("A\n---\nB", 1000);
    expect(chunks.join("\n")).not.toMatch(/^---$/m);
  });

  it("ignores blank input and normalizes CRLF", () => {
    expect(chunkText("   \n\n  ")).toEqual([]);
    expect(chunkText("A\r\n\r\nB", 1)).toEqual(["A", "B"]);
  });
});
