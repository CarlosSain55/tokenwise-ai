import { postJson } from "@/lib/api";
import type { ContextSelectionRequest, ContextSelectionResult } from "./types";

export function selectContexts(request: ContextSelectionRequest) {
  return postJson<ContextSelectionResult>("/api/v1/context/select", request);
}
