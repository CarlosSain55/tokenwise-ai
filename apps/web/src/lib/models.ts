"use client";

/**
 * Supported models come from the API (`GET /api/v1/models`), which is the single
 * source of truth. Add new models in apps/api/app/engine/models.py only.
 */
import { useEffect, useState } from "react";
import { getJson } from "./api";

export type ModelChoice = string;
export type CompressionLevel = "safe" | "balanced" | "aggressive";

export interface ModelInfo {
  id: string;
  label: string;
  provider: "openai" | "anthropic";
  available: boolean;
  counting: "local" | "remote";
  note: string;
}

export interface Capabilities {
  default_model: string;
  models: ModelInfo[];
  compression_levels: CompressionLevel[];
  semantic_ranking: boolean;
}

/** Used only until the API answers (or if it is offline). */
export const DEFAULT_MODEL = "gpt-4o-mini";

const FALLBACK: Capabilities = {
  default_model: DEFAULT_MODEL,
  models: [
    {
      id: DEFAULT_MODEL,
      label: "GPT-4o mini",
      provider: "openai",
      available: true,
      counting: "local",
      note: "",
    },
  ],
  compression_levels: ["safe", "balanced", "aggressive"],
  semantic_ranking: false,
};

let cache: Promise<Capabilities> | null = null;

function loadCapabilities(): Promise<Capabilities> {
  cache ??= getJson<Capabilities>("/api/v1/models").catch(() => {
    cache = null; // retry on next mount
    return FALLBACK;
  });
  return cache;
}

/** Server capabilities (models, levels, semantic ranking), fetched once per page load. */
export function useCapabilities(): Capabilities {
  const [capabilities, setCapabilities] = useState<Capabilities>(FALLBACK);
  useEffect(() => {
    let active = true;
    void loadCapabilities().then((data) => {
      if (active) setCapabilities(data);
    });
    return () => {
      active = false;
    };
  }, []);
  return capabilities;
}

export function findModel(
  capabilities: Capabilities,
  id: string,
): ModelInfo | undefined {
  return capabilities.models.find((model) => model.id === id);
}
