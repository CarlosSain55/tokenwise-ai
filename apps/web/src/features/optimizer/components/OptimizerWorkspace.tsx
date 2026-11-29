"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AnimatePresence } from "motion/react";
import {
  ArrowRight,
  Check,
  Clipboard,
  CornerUpLeft,
  Info,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { ModelOptions, RemoteCountingNote } from "@/components/ui/ModelOptions";
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard";
import { useHydrated } from "@/hooks/useHydrated";
import { NotReadyHint } from "@/components/ui/NotReadyHint";
import { ApiError, postJson } from "@/lib/api";
import { applyDiff, diffWords } from "@/lib/diff";
import { formatNumber } from "@/lib/format";
import {
  DEFAULT_MODEL,
  findModel,
  useCapabilities,
  type CompressionLevel,
  type ModelChoice,
} from "@/lib/models";
import { useAuth } from "@/lib/session";
import { findRun, recordRun } from "../../history/useHistory";
import { optimizePrompt } from "../api";
import { LEVEL_DESCRIPTIONS, type OptimizationResult } from "../types";
import { ChangesPanel } from "./ChangesPanel";
import { DiffView } from "./DiffView";
import { OptimizationResults } from "./OptimizationResults";
import { RelevancePanel } from "./RelevancePanel";
import { SimilarityPanel } from "./SimilarityPanel";

const MAX_PROMPT_CHARS = 100_000;
const CONCISE_KEY = "tokenwise:concise-answer";
/** Measured with scripts/evaluate_quality.py (docs, section 17). */
const CONCISE_HINT =
  "Adds one short line (shown in green, undo it anytime); skipped if your prompt already sets a length.";
const RECOUNT_DELAY_MS = 400;

const DEMO_PROMPT = `Hello! Could you please help me write a Python function that sorts a list?
I would like you to make sure that the function is efficient.   Please use type hints.


In order to test it, please write a few unit tests as well as a short explanation.
Please use type hints.
Thank you so much in advance!`;

type View = "changes" | "clean";

/** All user actions stay local until explicitly submitted to the API. */
export function OptimizerWorkspace() {
  const { status } = useAuth();
  const signedIn = status === "authenticated";
  const capabilities = useCapabilities();

  const [prompt, setPrompt] = useState(DEMO_PROMPT);
  const [model, setModel] = useState<ModelChoice>(DEFAULT_MODEL);
  const [level, setLevel] = useState<CompressionLevel>("balanced");
  const [concise, setConcise] = useState(true);

  // Remember the concise-answer choice in this browser.
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(CONCISE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restore saved preference
      if (saved === "false") setConcise(false);
    } catch {
      /* storage unavailable: keep the default */
    }
  }, []);

  function updateConcise(next: boolean) {
    setConcise(next);
    setResult(null);
    try {
      window.localStorage.setItem(CONCISE_KEY, String(next));
    } catch {
      /* ignore */
    }
  }
  const [result, setResult] = useState<OptimizationResult | null>(null);
  const [error, setError] = useState<{
    message: string;
    login?: boolean;
  } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [savePromptText, setSavePromptText] = useState(false);
  const [reverted, setReverted] = useState<Set<number>>(() => new Set());
  const [view, setView] = useState<View>("changes");
  const [editedTokens, setEditedTokens] = useState<number | null>(null);
  const { copied, copy } = useCopyToClipboard();

  // Inputs stay disabled until the page is interactive, so early clicks aren't lost.
  const ready = useHydrated();
  const busy = loading || !ready;
  const tooLong = prompt.length > MAX_PROMPT_CHARS;
  const selectedModel = findModel(capabilities, model);

  const parts = useMemo(
    () =>
      result ? diffWords(result.original_text, result.optimized_text) : null,
    [result],
  );
  const finalText = useMemo(() => {
    if (!result) return "";
    return parts ? applyDiff(parts, reverted) : result.optimized_text;
  }, [result, parts, reverted]);
  const edited = result !== null && finalText !== result.optimized_text;

  // "Reuse optimized prompt" from History links here as /optimizer#<record id>.
  useEffect(() => {
    if (status === "loading") return;
    const id = decodeURIComponent(window.location.hash.slice(1));
    if (!id) return;
    let active = true;
    void findRun(id, signedIn).then((record) => {
      if (!active || typeof record?.optimized_text !== "string") return;
      setPrompt(record.optimized_text);
      if (findModel(capabilities, record.model)) setModel(record.model);
      setNotice("Loaded a prompt from your history.");
    });
    return () => {
      active = false;
    };
    // Run once the sign-in state is known; capabilities only refine the model.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  // Re-measure after the user undoes some changes.
  useEffect(() => {
    if (!result || !edited) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- reset derived count
      setEditedTokens(null);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      postJson<{ tokens: number }>("/api/v1/tokens/count", {
        text: finalText,
        model: result.model,
      })
        .then((data) => active && setEditedTokens(data.tokens))
        .catch(() => active && setEditedTokens(null));
    }, RECOUNT_DELAY_MS);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [result, edited, finalText]);

  function resetResult() {
    setResult(null);
    setReverted(new Set());
    setEditedTokens(null);
  }

  function updatePrompt(next: string) {
    setPrompt(next);
    resetResult();
    setError(null);
    setNotice(null);
  }

  function toggleHunk(index: number) {
    setReverted((current) => {
      const next = new Set(current);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }

  async function handleOptimize() {
    if (!prompt.trim() || tooLong || loading) return;
    setLoading(true);
    resetResult();
    setError(null);
    setNotice(null);

    try {
      const analysis = await optimizePrompt({
        prompt,
        model,
        level,
        concise_answer: concise,
      });
      setResult(analysis);
      setView("changes");
      const { saved, where } = await recordRun(
        analysis,
        savePromptText,
        signedIn,
      );
      setSavePromptText(false);
      if (!saved) {
        setNotice(
          "Analysis completed, but this run could not be saved to history.",
        );
      } else if (signedIn && where === "local") {
        setNotice(
          "Saved in this browser because your account could not be reached.",
        );
      }
    } catch (cause) {
      const loginRequired =
        cause instanceof ApiError && cause.code === "LOGIN_REQUIRED";
      setError({
        message:
          cause instanceof Error ? cause.message : "Unknown optimization error",
        login: loginRequired,
      });
    } finally {
      setLoading(false);
    }
  }

  async function handleCopy() {
    if (!result) return;
    const ok = await copy(finalText);
    if (!ok)
      setError({
        message:
          "Could not copy the result. Select and copy the text manually.",
      });
  }

  const changeCount =
    parts?.filter((part) => part.type === "change").length ?? 0;

  return (
    <>
      <PageHeader
        kicker="OPTIMIZATION ENGINE"
        title="Prompt Optimizer"
        description="Remove filler, repeats and wordiness. Code is never changed, and you can undo any edit."
      />

      <div className="optimizer-toolbar">
        <div className="toolbar-title">
          <Sparkles size={17} /> NEW OPTIMIZATION
        </div>
        <div className="model-selector">
          <label htmlFor="model">MODEL</label>
          <select
            id="model"
            value={model}
            disabled={busy}
            onChange={(event) => {
              setModel(event.target.value);
              resetResult();
            }}
          >
            <ModelOptions models={capabilities.models} signedIn={signedIn} />
          </select>
          <label htmlFor="level">LEVEL</label>
          <select
            id="level"
            value={level}
            disabled={busy}
            title={LEVEL_DESCRIPTIONS[level]}
            onChange={(event) => {
              setLevel(event.target.value as CompressionLevel);
              resetResult();
            }}
          >
            {capabilities.compression_levels.map((name) => (
              <option key={name} value={name}>
                {name[0].toUpperCase() + name.slice(1)}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="toolbar-hint">
        {LEVEL_DESCRIPTIONS[level]}.
        <label className="checkbox-row concise-toggle">
          <input
            type="checkbox"
            checked={concise}
            disabled={busy}
            onChange={(event) => updateConcise(event.target.checked)}
          />
          <span>
            <strong>Ask for a concise answer</strong> — answers usually cost far
            more tokens than prompts. {CONCISE_HINT}
          </span>
        </label>
        <RemoteCountingNote model={selectedModel} />
      </div>

      <div className="optimizer-panels">
        <section className="prompt-panel">
          <div className="panel-heading">
            <div>
              <span className="panel-dot original-dot" /> ORIGINAL PROMPT
            </div>
            <span className={tooLong ? "error-text" : undefined}>
              {formatNumber(prompt.length)} / {formatNumber(MAX_PROMPT_CHARS)}{" "}
              characters
            </span>
          </div>
          <textarea
            aria-label="Original prompt"
            value={prompt}
            disabled={busy}
            onChange={(event) => updatePrompt(event.target.value)}
            onKeyDown={(event) => {
              // Ctrl/Cmd + Enter submits.
              if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
                event.preventDefault();
                void handleOptimize();
              }
            }}
            placeholder="Paste your prompt or multi-line context here..."
            spellCheck={false}
          />
          <div className="panel-foot">
            <span>
              English prompts. Code and `inline code` are never changed.
            </span>
            <span className="button-group">
              <button
                type="button"
                className="text-button"
                disabled={busy}
                onClick={() => updatePrompt(DEMO_PROMPT)}
              >
                Load sample
              </button>
              <button
                type="button"
                className="text-button"
                disabled={busy || !prompt}
                onClick={() => updatePrompt("")}
              >
                Clear
              </button>
            </span>
          </div>
        </section>

        <section className="prompt-panel output-panel">
          <div className="panel-heading">
            <div>
              <span className="panel-dot optimized-dot" /> OPTIMIZED PROMPT
            </div>
            <div className="button-group">
              {result && parts && changeCount > 0 && (
                <div
                  className="segmented"
                  role="group"
                  aria-label="Output view"
                >
                  <button
                    type="button"
                    aria-pressed={view === "changes"}
                    onClick={() => setView("changes")}
                  >
                    Changes
                  </button>
                  <button
                    type="button"
                    aria-pressed={view === "clean"}
                    onClick={() => setView("clean")}
                  >
                    Clean
                  </button>
                </div>
              )}
              <button
                type="button"
                className="icon-button"
                disabled={!result}
                onClick={handleCopy}
                aria-label={copied ? "Copied" : "Copy optimized prompt"}
                title="Copy"
              >
                {copied ? <Check size={17} /> : <Clipboard size={17} />}
              </button>
            </div>
          </div>
          {result ? (
            view === "changes" && parts && changeCount > 0 ? (
              <DiffView
                parts={parts}
                reverted={reverted}
                onToggle={toggleHunk}
              />
            ) : (
              <div className="result-text" data-testid="result-text">
                {finalText}
              </div>
            )
          ) : (
            <div className="empty-result">
              <div className="empty-ring">
                <Sparkles size={24} />
              </div>
              <b>Ready to optimize.</b>
              <span>Your optimized prompt will appear here.</span>
            </div>
          )}
          <div className="panel-foot">
            <span>
              {result
                ? changeCount > 0
                  ? `${changeCount} edit(s) — click any highlighted edit to undo it`
                  : "No edits were needed"
                : "Every edit stays visible and can be undone."}
            </span>
            {result && (
              <span className="button-group">
                {reverted.size > 0 && (
                  <button
                    type="button"
                    className="text-button"
                    onClick={() => setReverted(new Set())}
                  >
                    Redo all
                  </button>
                )}
                <button
                  type="button"
                  className="text-button"
                  onClick={() => updatePrompt(finalText)}
                  title="Put this text in the input to optimize it again"
                >
                  <CornerUpLeft size={13} aria-hidden /> Use as input
                </button>
              </span>
            )}
          </div>
        </section>
      </div>

      <div className="optimizer-actions">
        <button
          type="button"
          className="optimize-button"
          onClick={handleOptimize}
          disabled={busy || !prompt.trim() || tooLong}
          title="Ctrl + Enter"
        >
          {loading ? (
            <RefreshCw size={17} className="spin" />
          ) : (
            <Sparkles size={17} />
          )}
          {!ready ? "Loading…" : loading ? "Analyzing…" : "Analyze & optimize"}
          <ArrowRight size={17} />
        </button>
        <label className="checkbox-row save-toggle">
          <input
            type="checkbox"
            checked={savePromptText}
            disabled={busy}
            onChange={(event) => setSavePromptText(event.target.checked)}
          />
          <span>
            Save prompt text with this run{" "}
            {signedIn ? "(in your account)" : "(in this browser)"}
          </span>
        </label>
        <span>
          <ShieldCheck size={16} /> Compression never adds tokens; every edit is
          shown
        </span>
      </div>

      <NotReadyHint ready={ready} />
      {tooLong && (
        <div className="error-banner" role="alert">
          <Info size={18} />
          The prompt is longer than {formatNumber(MAX_PROMPT_CHARS)} characters.
          Shorten it to analyze.
        </div>
      )}
      {error && (
        <div className="error-banner" role="alert">
          <Info size={18} />
          <span>
            {error.message}{" "}
            {error.login && (
              <Link href="/signin?callbackUrl=/optimizer">Sign in</Link>
            )}
          </span>
        </div>
      )}
      {notice && (
        <p className="notice-banner" role="status">
          {notice}
        </p>
      )}

      <AnimatePresence>
        {result && (
          <OptimizationResults
            result={result}
            price={selectedModel?.input_price_per_million ?? null}
            pricesAsOf={capabilities.prices_as_of}
            editedTokens={edited ? editedTokens : null}
          />
        )}
      </AnimatePresence>
      {result && <ChangesPanel result={result} />}
      {result && <RelevancePanel relevance={result.relevance ?? null} />}
      {result && <SimilarityPanel matches={result.similarity_matches ?? []} />}

      <div className="optimizer-note">
        <Info size={17} />
        <p>
          Everything here is free: token counts use the real OpenAI / GitHub
          Copilot (GPT) tokenizers locally, with no API key. Claude models
          appear only if the server owner adds an Anthropic API key.
        </p>
      </div>
    </>
  );
}
