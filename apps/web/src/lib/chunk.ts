/**
 * Split a long document into context blocks for Context Selection.
 *
 * Paragraphs (blank-line separated) are the natural unit. A heading stays with the
 * paragraph after it; short paragraphs are merged up to `maxChars`; a paragraph that
 * is too long is split at sentence ends, then at spaces as a last resort.
 */

export const DEFAULT_CHUNK_CHARS = 800;
export const BLOCK_JOINER = "\n---\n";

const HEADING = /^(#{1,6}\s|[A-Z][^.!?]{0,80}:$)/;

function splitLong(paragraph: string, maxChars: number): string[] {
  if (paragraph.length <= maxChars) return [paragraph];
  const sentences = paragraph.match(/[^.!?]+(?:[.!?]+["')\]]*\s*|$)/g) ?? [
    paragraph,
  ];
  const pieces: string[] = [];
  let current = "";
  for (const sentence of sentences) {
    if (current && (current + sentence).length > maxChars) {
      pieces.push(current.trim());
      current = "";
    }
    if (sentence.length > maxChars) {
      // A single huge "sentence": cut at word boundaries.
      for (const word of sentence.split(/(\s+)/)) {
        if (current && (current + word).length > maxChars) {
          pieces.push(current.trim());
          current = "";
        }
        current += word;
      }
    } else {
      current += sentence;
    }
  }
  if (current.trim()) pieces.push(current.trim());
  return pieces;
}

export function chunkText(
  text: string,
  maxChars = DEFAULT_CHUNK_CHARS,
): string[] {
  const paragraphs = text
    .replace(/\r\n/g, "\n")
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  let current = "";
  let pendingHeading = "";

  for (const paragraph of paragraphs) {
    if (HEADING.test(paragraph) && !paragraph.includes("\n")) {
      if (current) chunks.push(current);
      current = "";
      pendingHeading = pendingHeading
        ? `${pendingHeading}\n${paragraph}`
        : paragraph;
      continue;
    }
    for (const piece of splitLong(paragraph, maxChars)) {
      const withHeading = pendingHeading
        ? `${pendingHeading}\n${piece}`
        : piece;
      pendingHeading = "";
      if (current && (current + "\n\n" + withHeading).length > maxChars) {
        chunks.push(current);
        current = withHeading;
      } else {
        current = current ? `${current}\n\n${withHeading}` : withHeading;
      }
    }
  }
  if (pendingHeading)
    current = current ? `${current}\n\n${pendingHeading}` : pendingHeading;
  if (current) chunks.push(current);
  // A block must never contain the separator line itself.
  return chunks.map((chunk) => chunk.replace(/^---$/gm, "—"));
}
