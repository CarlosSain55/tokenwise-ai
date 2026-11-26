"use client";

import { useEffect, useState } from "react";
import { AnimatePresence } from "motion/react";
import {
  ArrowRight,
  Check,
  Clipboard,
  Info,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { ModelOptions, RemoteCountingNote } from "@/components/ui/ModelOptions";
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard";
import { formatNumber } from "@/lib/format";
import {
  DEFAULT_MODEL,
  findModel,
  useCapabilities,
  type CompressionLevel,
  type ModelChoice,
} from "@/lib/models";
import { loadHistory, saveHistory } from "../../history/storage";
import { optimizePrompt } from "../api";
import { LEVEL_DESCRIPTIONS, type OptimizationResult } from "../types";
import { ChangesPanel } from "./ChangesPanel";
import { OptimizationResults } from "./OptimizationResults";
import { SimilarityPanel } from "./SimilarityPanel";

const DEMO_PROMPT = `Hello! Could you please help me write a Python function that sorts a list?
I would like you to make sure that the function is efficient.   Please use type hints.


In order to test it, please write a few unit tests as well as a short explanation.
Please use type hints.
Thank you so much in advance!`;

/** All user actions stay local until explicitly submitted to FastAPI. */
export function OptimizerWorkspace() {
  const [prompt, setPrompt] = useState(DEMO_PROMPT);
  const [model, setModel] = useState<ModelChoice>(DEFAULT_MODEL);
  const [level, setLevel] = useState<CompressionLevel>("balanced");
  const capabilities = useCapabilities();
  const [result, setResult] = useState<OptimizationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [savePromptText, setSavePromptText] = useState(false);
  const { copied, copy } = useCopyToClipboard();

  // "Reuse optimized prompt" from History links here as /optimizer#<record id>.
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (!id) return;
    const record = loadHistory().find(
      (item) => encodeURIComponent(item.id) === id,
    );
    if (record?.optimized_text === undefined) return;
    /* eslint-disable react-hooks/set-state-in-effect -- one-time hydration from localStorage */
    setPrompt(record.optimized_text);
    setModel(record.model); // the API validates it on submit
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  function updatePrompt(next: string) {
    setPrompt(next);
    setResult(null);
    setError(null);
  }

  async function handleOptimize() {
    if (!prompt.trim()) return;
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const analysis = await optimizePrompt({ prompt, model, level });
      setResult(analysis);
      const recorded = saveHistory(analysis, savePromptText);
      setSavePromptText(false);
      if (!recorded)
        setError(
          "Analysis completed, but this browser could not save the run.",
        );
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "Unknown optimization error",
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleCopy() {
    if (!result) return;
    const ok = await copy(result.optimized_text);
    setError(
      ok
        ? null
        : "Could not copy the result. Select and copy the text manually.",
    );
  }

  return (
    <>
      <PageHeader
        kicker="OPTIMIZATION ENGINE"
        title="Prompt Optimizer"
        description="Measure and reduce redundant context. Preserve what matters."
        actions={
          <div className="workspace-status">
            <span className="online-dot" /> LOCAL WORKSPACE
          </div>
        }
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
            disabled={loading}
            onChange={(event) => {
              setModel(event.target.value);
              setResult(null);
            }}
          >
            <ModelOptions models={capabilities.models} />
          </select>
          <label htmlFor="level">LEVEL</label>
          <select
            id="level"
            value={level}
            disabled={loading}
            title={LEVEL_DESCRIPTIONS[level]}
            onChange={(event) => {
              setLevel(event.target.value as CompressionLevel);
              setResult(null);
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
        <RemoteCountingNote model={findModel(capabilities, model)} />
      </div>

      <div className="optimizer-panels">
        <section className="prompt-panel">
          <div className="panel-heading">
            <div>
              <span className="panel-dot original-dot" /> ORIGINAL PROMPT
            </div>
            <span>{formatNumber(prompt.length)} characters</span>
          </div>
          <textarea
            aria-label="Original prompt"
            value={prompt}
            disabled={loading}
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
            <span>Code blocks and `inline code` are never changed.</span>
            <span className="button-group">
              <button
                type="button"
                className="text-button"
                disabled={loading}
                onClick={() => updatePrompt(DEMO_PROMPT)}
              >
                Load sample
              </button>
              <button
                type="button"
                className="text-button"
                disabled={loading}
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
            <button
              type="button"
              className="icon-button"
              disabled={!result}
              onClick={handleCopy}
              aria-label={copied ? "Copied" : "Copy optimized prompt"}
            >
              {copied ? <Check size={17} /> : <Clipboard size={17} />}
            </button>
          </div>
          {result ? (
            <div className="result-text">{result.optimized_text}</div>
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
                ? `${result.changes.length} kind(s) of change · ${result.removed_lines} line(s) removed`
                : "Changes stay visible and reversible."}
            </span>
            {result && <span className="result-model">{result.model}</span>}
          </div>
        </section>
      </div>

      <div className="optimizer-actions">
        <button
          type="button"
          className="optimize-button"
          onClick={handleOptimize}
          disabled={loading || !prompt.trim()}
          title="Ctrl + Enter"
        >
          {loading ? (
            <RefreshCw size={17} className="spin" />
          ) : (
            <Sparkles size={17} />
          )}
          {loading ? "Analyzing…" : "Analyze & optimize"}
          <ArrowRight size={17} />
        </button>
        <label className="checkbox-row save-toggle">
          <input
            type="checkbox"
            checked={savePromptText}
            disabled={loading}
            onChange={(event) => setSavePromptText(event.target.checked)}
          />
          <span>Save prompt text for this run in this browser</span>
        </label>
        <span>
          <ShieldCheck size={16} /> Never returns more tokens than you sent
        </span>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          <Info size={18} />
          {error}
        </div>
      )}

      <AnimatePresence>
        {result && <OptimizationResults result={result} />}
      </AnimatePresence>
      {result && <ChangesPanel result={result} />}
      {result && <SimilarityPanel matches={result.similarity_matches ?? []} />}

      <div className="optimizer-note">
        <Info size={17} />
        <p>
          OpenAI and GitHub Copilot (GPT) models are counted locally with their
          real tokenizers. Claude models are counted exactly by Anthropic&apos;s
          token-counting API when the server has an API key.
        </p>
      </div>
    </>
  );
}
