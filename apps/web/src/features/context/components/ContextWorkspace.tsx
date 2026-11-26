"use client";

import { useMemo, useState } from "react";
import { Layers3, RefreshCw } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { ModelOptions, RemoteCountingNote } from "@/components/ui/ModelOptions";
import {
  DEFAULT_MODEL,
  findModel,
  useCapabilities,
  type ModelChoice,
} from "@/lib/models";
import { selectContexts } from "../api";
import {
  BLOCK_SEPARATOR,
  MAX_TOKEN_BUDGET,
  type ContextSelectionResult,
  type RankingMode,
} from "../types";
import { ContextBlocksPanel } from "./ContextBlocksPanel";
import { FinalPromptPanel } from "./FinalPromptPanel";
import { QualityDiagnosticsPanel } from "./QualityDiagnosticsPanel";
import { TokenSavingsPanel } from "./TokenSavingsPanel";

const SAMPLE_QUERY = "Explain Python async functions";
const SAMPLE_CONTEXTS = [
  "Database indexing improves SQL query performance.",
  "Python async functions use async and await for asynchronous execution.",
  "CSS controls the styling and layout of websites.",
  "Python event loops manage asynchronous tasks and coroutines.",
].join("\n---\n");

const PREVIEW_CHARS = 140;

function splitBlocks(input: string): string[] {
  return input.split(BLOCK_SEPARATOR).filter((part) => part.trim());
}

export function ContextWorkspace() {
  const [query, setQuery] = useState(SAMPLE_QUERY);
  const [contextInput, setContextInput] = useState(SAMPLE_CONTEXTS);
  const [budget, setBudget] = useState(50);
  const [model, setModel] = useState<ModelChoice>(DEFAULT_MODEL);
  const [ranking, setRanking] = useState<RankingMode>("auto");
  const capabilities = useCapabilities();
  const [mandatoryIndices, setMandatoryIndices] = useState<number[]>([]);
  const [result, setResult] = useState<ContextSelectionResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Same block boundaries are sent to the API, so indices stay aligned.
  const contextBlocks = useMemo(
    () => splitBlocks(contextInput),
    [contextInput],
  );
  const budgetValid =
    Number.isInteger(budget) && budget >= 1 && budget <= MAX_TOKEN_BUDGET;
  const canSubmit =
    !loading && budgetValid && query.trim() !== "" && contextBlocks.length > 0;

  /** Any input change invalidates the previous result. */
  function invalidate() {
    setResult(null);
    setError(null);
  }

  function toggleMandatory(index: number, checked: boolean) {
    setMandatoryIndices((current) =>
      checked
        ? [...new Set([...current, index])].sort((a, b) => a - b)
        : current.filter((item) => item !== index),
    );
    invalidate();
  }

  async function analyze() {
    if (!canSubmit) {
      setError("Enter a query, at least one context block and a valid budget.");
      return;
    }
    setLoading(true);
    invalidate();
    try {
      setResult(
        await selectContexts({
          query,
          contexts: contextBlocks,
          model,
          token_budget: budget,
          mandatory_indices: mandatoryIndices,
          ranking,
        }),
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Request failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="stack">
      <PageHeader
        kicker="HACO / CONTEXT INTELLIGENCE"
        title="Context Selection"
        description="Rank relevant information and compose context within a token budget."
      />

      <section className="result-stats form-stack" aria-label="Selection input">
        <label className="field">
          <span className="field-label">User query</span>
          <textarea
            rows={3}
            value={query}
            disabled={loading}
            onChange={(e) => {
              setQuery(e.target.value);
              invalidate();
            }}
          />
        </label>

        <label className="field">
          <span className="field-label">Context blocks</span>
          <span className="field-hint">
            Separate each block with a line containing only <code>---</code>.{" "}
            {contextBlocks.length} block(s) detected.
          </span>
          <textarea
            rows={10}
            value={contextInput}
            disabled={loading}
            spellCheck={false}
            onChange={(e) => {
              setContextInput(e.target.value);
              setMandatoryIndices([]);
              invalidate();
            }}
          />
        </label>

        <fieldset className="inset-card">
          <legend className="field-label">Mandatory context protection</legend>
          <p className="field-hint">
            Protected blocks are always kept, even with low relevance.
          </p>
          {contextBlocks.map((block, index) => (
            <label key={index} className="checkbox-row">
              <input
                type="checkbox"
                checked={mandatoryIndices.includes(index)}
                disabled={loading}
                onChange={(event) =>
                  toggleMandatory(index, event.target.checked)
                }
              />
              <span>
                <strong>Block {index + 1}</strong>
                <span className="muted block-preview">
                  {block.length > PREVIEW_CHARS
                    ? `${block.slice(0, PREVIEW_CHARS)}…`
                    : block}
                </span>
              </span>
            </label>
          ))}
          <small className="muted">
            {mandatoryIndices.length} mandatory block(s) selected
          </small>
        </fieldset>

        <div className="field-row">
          <label className="field">
            <span className="field-label">Token budget</span>
            <input
              type="number"
              min={1}
              max={MAX_TOKEN_BUDGET}
              value={Number.isNaN(budget) ? "" : budget}
              disabled={loading}
              aria-invalid={!budgetValid}
              onChange={(e) => {
                setBudget(e.target.valueAsNumber);
                invalidate();
              }}
            />
          </label>
          <label className="field">
            <span className="field-label">Model</span>
            <select
              value={model}
              disabled={loading}
              onChange={(e) => {
                setModel(e.target.value);
                invalidate();
              }}
            >
              <ModelOptions models={capabilities.models} />
            </select>
            <RemoteCountingNote model={findModel(capabilities, model)} />
          </label>
          <label className="field">
            <span className="field-label">Relevance ranking</span>
            <select
              value={ranking}
              disabled={loading}
              onChange={(e) => {
                setRanking(e.target.value as RankingMode);
                invalidate();
              }}
            >
              <option value="auto">
                Auto (
                {capabilities.semantic_ranking ? "meaning + words" : "words"})
              </option>
              <option value="lexical">Shared words only (BM25)</option>
              <option value="hybrid" disabled={!capabilities.semantic_ranking}>
                Meaning + words
                {capabilities.semantic_ranking
                  ? ""
                  : " — not installed on server"}
              </option>
            </select>
          </label>
        </div>

        <button
          type="button"
          className="optimize-button"
          disabled={!canSubmit}
          onClick={analyze}
        >
          {loading ? (
            <RefreshCw size={17} className="spin" />
          ) : (
            <Layers3 size={17} />
          )}
          {loading ? "Analyzing…" : "Select relevant context"}
        </button>

        {error && (
          <p role="alert" className="error-banner">
            {error}
          </p>
        )}
      </section>

      {result && (
        <>
          <TokenSavingsPanel result={result} />
          <QualityDiagnosticsPanel result={result} />
          <ContextBlocksPanel result={result} />
          <FinalPromptPanel result={result} />
        </>
      )}
    </div>
  );
}
