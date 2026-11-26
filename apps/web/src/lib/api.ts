import { clearApiToken, getApiToken } from "./apiToken";

export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

/** Friendly messages for well-known HTTP failures. */
const STATUS_MESSAGES: Record<number, string> = {
  401: "Please sign in to continue.",
  404: "Not found.",
  413: "The request is too large. Reduce the amount of text and try again.",
  422: "Check the text and input limits before trying again.",
  429: "Too many requests. Wait a moment and try again.",
  503: "A required service is temporarily unavailable. Try again shortly.",
};

const OFFLINE_MESSAGE =
  "Could not reach the TokenWise API. Check that the backend is running.";

/** An API failure with its HTTP status and machine-readable code (if any). */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Turn a FastAPI error body into a readable sentence when it has one. */
export function describeError(status: number, detail: unknown): string {
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const d = detail as Record<string, unknown>;
    if (d.code === "MANDATORY_BUDGET_INSUFFICIENT") {
      return `Mandatory context requires ${d.mandatory_tokens_required} tokens. Increase the budget from ${d.token_budget}.`;
    }
    if (typeof d.message === "string") return d.message;
  }
  if (typeof detail === "string") return detail;
  // Pydantic validation errors: [{ msg: "Value error, ..." }]
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") {
    return String(detail[0].msg).replace(/^Value error, /, "");
  }
  return (
    STATUS_MESSAGES[status] ??
    `The API could not complete the request (HTTP ${status}).`
  );
}

function errorCode(detail: unknown): string | undefined {
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const code = (detail as Record<string, unknown>).code;
    return typeof code === "string" ? code : undefined;
  }
  return undefined;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  retried = false,
): Promise<T> {
  const headers = new Headers(init.headers);
  const token = await getApiToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(API_URL + path, { ...init, headers });
  } catch {
    throw new ApiError(OFFLINE_MESSAGE, 0, "OFFLINE");
  }

  if (response.ok) {
    return (response.status === 204 ? undefined : await response.json()) as T;
  }

  const payload = await response.json().catch(() => null);
  const code = errorCode(payload?.detail);
  // A token can expire between fetching and using it: refresh once and retry.
  if (response.status === 401 && code === "INVALID_TOKEN" && !retried) {
    clearApiToken();
    return request<T>(path, init, true);
  }
  throw new ApiError(
    describeError(response.status, payload?.detail),
    response.status,
    code,
  );
}

/** GET JSON from the TokenWise API, or throw an ApiError with a user-facing message. */
export function getJson<T>(path: string): Promise<T> {
  return request<T>(path);
}

/** POST JSON to the TokenWise API. */
export function postJson<T>(path: string, body: object): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** DELETE a resource on the TokenWise API. */
export function deleteJson(path: string): Promise<void> {
  return request<void>(path, { method: "DELETE" });
}
