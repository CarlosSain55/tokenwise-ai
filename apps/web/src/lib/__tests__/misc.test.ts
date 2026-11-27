import { describe, expect, it } from "vitest";
import { describeError } from "../api";
import { costPerThousandRequests, formatUsd } from "../cost";
import { clampPercent } from "../format";
import { isHistoryRecord } from "../../features/history/storage";

describe("describeError", () => {
  it("explains the mandatory budget conflict", () => {
    const message = describeError(409, {
      code: "MANDATORY_BUDGET_INSUFFICIENT",
      mandatory_tokens_required: 12,
      token_budget: 5,
    });
    expect(message).toContain("12 tokens");
    expect(message).toContain("from 5");
  });

  it("uses structured messages, strings and validation errors", () => {
    expect(
      describeError(401, { code: "LOGIN_REQUIRED", message: "Sign in." }),
    ).toBe("Sign in.");
    expect(describeError(422, "Bad input")).toBe("Bad input");
    expect(describeError(422, [{ msg: "Value error, Prompt too long" }])).toBe(
      "Prompt too long",
    );
  });

  it("falls back to status messages", () => {
    expect(describeError(429, null)).toMatch(/Too many requests/);
    expect(describeError(418, null)).toContain("HTTP 418");
  });
});

describe("cost", () => {
  it("computes cost per 1,000 requests", () => {
    // 1,000 tokens at $2.50 / 1M tokens, 1,000 times = $2.50
    expect(costPerThousandRequests(1000, 2.5)).toBeCloseTo(2.5);
    expect(costPerThousandRequests(1000, null)).toBeNull();
  });

  it("formats small and large amounts", () => {
    expect(formatUsd(0)).toBe("$0");
    expect(formatUsd(0.0042)).toBe("$0.0042");
    expect(formatUsd(0.25)).toBe("$0.250");
    expect(formatUsd(1234.5)).toMatch(/^\$1,234\.50$/);
  });
});

describe("clampPercent", () => {
  it("clamps and tolerates bad numbers", () => {
    expect(clampPercent(-5)).toBe(0);
    expect(clampPercent(150)).toBe(100);
    expect(clampPercent(Number.NaN)).toBe(0);
  });
});

describe("isHistoryRecord", () => {
  const valid = {
    id: "1",
    created_at: "2026-11-27T10:00:00Z",
    model: "gpt-4o",
    original_tokens: 10,
    optimized_tokens: 8,
    saved_tokens: 2,
    reduction_percentage: 20,
  };

  it("accepts valid records (with or without text)", () => {
    expect(isHistoryRecord(valid)).toBe(true);
    expect(
      isHistoryRecord({ ...valid, original_text: "a", optimized_text: null }),
    ).toBe(true);
  });

  it("rejects corrupted records", () => {
    expect(isHistoryRecord(null)).toBe(false);
    expect(isHistoryRecord({ ...valid, created_at: "not a date" })).toBe(false);
    expect(isHistoryRecord({ ...valid, saved_tokens: "2" })).toBe(false);
    expect(isHistoryRecord({ ...valid, original_tokens: Infinity })).toBe(
      false,
    );
  });
});

describe("randomId", () => {
  it("returns UUID-shaped ids even without crypto.randomUUID (insecure http pages)", async () => {
    const { randomId } = await import("../id");
    const original = globalThis.crypto.randomUUID;
    Object.defineProperty(globalThis.crypto, "randomUUID", {
      value: undefined,
      configurable: true,
    });
    try {
      const ids = new Set(Array.from({ length: 200 }, () => randomId()));
      expect(ids.size).toBe(200);
      for (const id of ids) {
        expect(id).toMatch(
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
        );
      }
    } finally {
      Object.defineProperty(globalThis.crypto, "randomUUID", {
        value: original,
        configurable: true,
      });
    }
  });
});
