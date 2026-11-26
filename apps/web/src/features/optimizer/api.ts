import { postJson } from "@/lib/api";
import type { OptimizationRequest, OptimizationResult } from "./types";

export function optimizePrompt(request: OptimizationRequest) {
  return postJson<OptimizationResult>("/api/v1/optimization/analyze", request);
}
