const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

/** Friendly messages for well-known HTTP failures. */
const STATUS_MESSAGES: Record<number, string> = {
  413: "The request is too large. Reduce the amount of text and try again.",
  422: "Check the text and input limits before trying again.",
  429: "Too many requests. Wait a moment and try again.",
};

const OFFLINE_MESSAGE =
  "Could not reach the TokenWise API. Check that FastAPI is running.";

/** Turn a FastAPI error body into a readable sentence when it has one. */
function describeError(status: number, detail: unknown): string {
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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, init);
  } catch {
    throw new Error(OFFLINE_MESSAGE);
  }
  if (response.ok) return (await response.json()) as T;
  const payload = await response.json().catch(() => null);
  throw new Error(describeError(response.status, payload?.detail));
}

/** GET JSON from the TokenWise API, or throw a user-facing Error. */
export function getJson<T>(path: string): Promise<T> {
  return request<T>(path);
}

/** POST JSON to the TokenWise API and return the parsed body, or throw a user-facing Error. */
export function postJson<T>(path: string, body: object): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
