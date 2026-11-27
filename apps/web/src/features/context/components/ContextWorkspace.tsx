"use client";

import Link from "next/link";
import { useMemo, useRef, useState } from "react";
import { useHydrated } from "@/hooks/useHydrated";
import { NotReadyHint } from "@/components/ui/NotReadyHint";
import { FileUp, Layers3, RefreshCw, Scissors } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { ModelOptions, RemoteCountingNote } from "@/components/ui/ModelOptions";
import {
  DEFAULT_MODEL,
  findModel,
  useCapabilities,
  type ModelChoice,
} from "@/lib/models";
import { ApiError } from "@/lib/api";
import { BLOCK_JOINER, chunkText } from "@/lib/chunk";
import { formatNumber } from "@/lib/format";
import { useAuth } from "@/lib/session";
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
const MAX_BLOCKS = 500;
const MAX_TOTAL_CHARS = 100_000;
const MAX_FILE_BYTES = 2_000_000;
const ACCEPTED_FILES =
  ".txt,.md,.markdown,.csv,.json,.log,.html,.htm,.xml,.yaml,.yml";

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
  const [error, setError] = useState<{
    message: string;
    login?: boolean;
  } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const { status } = useAuth();
  const signedIn = status === "authenticated";

  // Inputs stay disabled until the page is interactive, so early clicks aren't lost.
  const ready = useHydrated();
  const busy = loading || !ready;

  // Same block boundaries are sent to the API, so indices stay aligned.
  const contextBlocks = useMemo(
    () => splitBlocks(contextInput),
    [contextInput],
  );
  const budgetValid =
    Number.isInteger(budget) && budget >= 1 && budget <= MAX_TOKEN_BUDGET;
  const totalChars = contextBlocks.reduce(
    (sum, block) => sum + block.length,
    0,
  );
  const tooMuch =
    contextBlocks.length > MAX_BLOCKS || totalChars > MAX_TOTAL_CHARS;
  const canSubmit =
    !busy &&
    budgetValid &&
    !tooMuch &&
    query.trim() !== "" &&
    contextBlocks.length > 0;

  /** Any input change invalidates the previous result. */
  function invalidate() {
    setResult(null);
    setError(null);
  }

  function replaceContexts(next: string, message?: string) {
    setContextInput(next);
    setMandatoryIndices([]);
    invalidate();
    setNotice(message ?? null);
  }

  function splitAutomatically() {
    // Re-split everything, including blocks the user already separated.
    const chunks = chunkText(contextInput.split(BLOCK_SEPARATOR).join("\n\n"));
    replaceContexts(
      chunks.join(BLOCK_JOINER),
      `Split into ${chunks.length} block(s) by paragraph.`,
    );
  }

  async function loadFile(file: File) {
    if (file.size > MAX_FILE_BYTES) {
      setError({
        message: "That file is larger than 2 MB. Use a smaller excerpt.",
      });
      return;
    }
    try {
      const text = await file.text();
      const chunks = chunkText(text);
      if (!chunks.length) {
        setError({ message: "The file is empty." });
        return;
      }
      replaceContexts(
        chunks.join(BLOCK_JOINER),
        `Loaded “${file.name}” as ${chunks.length} block(s).`,
      );
    } catch {
      setError({ message: "Could not read that file as text." });
    }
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
      setError({
        message:
          "Enter a query, at least one context block and a valid budget.",
      });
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
      setError({
        message: cause instanceof Error ? cause.message : "Request failed.",
        login: cause instanceof ApiError && cause.code === "LOGIN_REQUIRED",
      });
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
            disabled={busy}
            onChange={(e) => {
              setQuery(e.target.value);
              invalidate();
            }}
          />
        </label>

        <div className="field">
          <div className="field-label-row">
            <label className="field-label" htmlFor="context-blocks">
              Context blocks
            </label>
            <span className="button-group">
              <button
                type="button"
                className="text-button"
                disabled={busy || !contextInput.trim()}
                onClick={splitAutomatically}
                title="Split the text into blocks at paragraph breaks"
              >
                <Scissors size={13} aria-hidden /> Split automatically
              </button>
              <button
                type="button"
                className="text-button"
                disabled={busy}
                onClick={() => fileInput.current?.click()}
              >
                <FileUp size={13} aria-hidden /> Upload file
              </button>
              <input
                ref={fileInput}
                type="file"
                accept={ACCEPTED_FILES}
                hidden
                data-testid="context-file"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void loadFile(file);
                  event.target.value = "";
                }}
              />
            </span>
          </div>
          <span className={`field-hint${tooMuch ? " error-text" : ""}`}>
            Paste a document and click <b>Split automatically</b>, or separate
            blocks yourself with a line containing only <code>---</code>.{" "}
            {contextBlocks.length} block(s), {formatNumber(totalChars)} /{" "}
            {formatNumber(MAX_TOTAL_CHARS)} characters
            {contextBlocks.length > MAX_BLOCKS && ` (max ${MAX_BLOCKS} blocks)`}
            .
          </span>
          <textarea
            id="context-blocks"
            rows={10}
            value={contextInput}
            disabled={busy}
            spellCheck={false}
            onChange={(e) => replaceContexts(e.target.value)}
          />
        </div>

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
                disabled={busy}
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
              disabled={busy}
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
              disabled={busy}
              onChange={(e) => {
                setModel(e.target.value);
                invalidate();
              }}
            >
              <ModelOptions models={capabilities.models} signedIn={signedIn} />
            </select>
            <RemoteCountingNote model={findModel(capabilities, model)} />
          </label>
          <label className="field">
            <span className="field-label">Relevance ranking</span>
            <select
              value={ranking}
              disabled={busy}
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
          {!ready
            ? "Loading…"
            : loading
            ? "Analyzing…"
            : "Select relevant context"}
        </button>

        <NotReadyHint ready={ready} />
        {error && (
          <p role="alert" className="error-banner">
            {error.message}{" "}
            {error.login && (
              <Link href="/signin?callbackUrl=/context">Sign in</Link>
            )}
          </p>
        )}
        {notice && !error && (
          <p role="status" className="notice-banner">
            {notice}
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
