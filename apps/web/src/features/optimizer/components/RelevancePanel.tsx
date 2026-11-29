import { Crosshair, ShieldCheck } from "lucide-react";
import { Notice, Panel } from "@/components/ui/Panel";
import type { RelevanceAnalysis, SentenceRelevance } from "../types";

const REASON_LABEL: Record<SentenceRelevance["reason"], string> = {
  instruction: "main instruction",
  constraint: "rule — protected",
  shared_words: "shares words (BM25)",
  similar_meaning: "similar meaning (embeddings)",
  continues_topic: "continues the sentence before",
  none: "no shared words or meaning",
};

/**
 * BM25 (+ embedding) relevance of each sentence to the prompt's instruction.
 * Advisory: low-relevance sentences are listed for review, never removed.
 */
export function RelevancePanel({
  relevance,
}: {
  relevance: RelevanceAnalysis | null;
}) {
  if (!relevance) return null;

  const flagged = relevance.sentences.filter((s) => s.role === "low_relevance");
  const protectedCount = relevance.sentences.filter(
    (s) => s.role === "instruction" || s.role === "constraint",
  ).length;
  const relatedCount = relevance.sentences.filter(
    (s) => s.role === "related",
  ).length;

  return (
    <Panel
      kicker={
        relevance.method === "hybrid"
          ? "RELEVANCE · BM25 + EMBEDDINGS"
          : "RELEVANCE · BM25"
      }
      title="Sentences vs. the main instruction"
      aside={<Crosshair size={22} aria-hidden />}
    >
      <blockquote className="relevance-instruction">
        {relevance.instruction}
      </blockquote>

      <ul className="chip-list relevance-counts">
        <li>
          <ShieldCheck size={13} aria-hidden /> {protectedCount} protected
        </li>
        <li>{relatedCount} related</li>
        <li className={flagged.length ? "chip-warn" : undefined}>
          {flagged.length} to review
        </li>
      </ul>

      {flagged.length === 0 ? (
        <p className="muted section-gap">
          Every sentence relates to the instruction or is a protected rule.
        </p>
      ) : (
        <ul className="similarity-list">
          {flagged.map((s) => (
            <li key={`${s.line}-${s.text}`} className="inset-card">
              <strong>Line {s.line}</strong>
              <span>{s.text}</span>
              <span className="muted relevance-reason">
                {REASON_LABEL[s.reason]}
                {s.semantic_score !== null &&
                  ` · meaning ${Math.round(s.semantic_score * 100)}%`}
              </span>
            </li>
          ))}
        </ul>
      )}

      <details className="relevance-details">
        <summary>All {relevance.sentences.length} sentences</summary>
        <ol>
          {relevance.sentences.map((s) => (
            <li key={`${s.line}-${s.text}`} data-role={s.role}>
              <span className="relevance-role">{REASON_LABEL[s.reason]}</span>
              {s.bm25_score > 0 && (
                <span className="muted"> · BM25 {s.bm25_score.toFixed(2)}</span>
              )}
              <div>{s.text}</div>
            </li>
          ))}
        </ol>
      </details>

      <Notice>
        Suggestions only. Delete a flagged sentence in the result if the answer
        doesn&apos;t need it. Background facts often share no words with the
        task.
      </Notice>
    </Panel>
  );
}
