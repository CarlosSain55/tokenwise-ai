/** Input-token cost helpers. Prices are USD per 1M input tokens (from GET /models). */

export const REQUESTS_BASIS = 1_000;

/** Cost of sending `tokens` input tokens `REQUESTS_BASIS` times. */
export function costPerThousandRequests(
  tokens: number,
  pricePerMillion: number | null | undefined,
): number | null {
  if (pricePerMillion == null || !Number.isFinite(pricePerMillion)) return null;
  return (tokens * pricePerMillion * REQUESTS_BASIS) / 1_000_000;
}

export function formatUsd(amount: number): string {
  if (amount === 0) return "$0";
  if (Math.abs(amount) < 0.01) return `$${amount.toFixed(4)}`;
  if (Math.abs(amount) < 1) return `$${amount.toFixed(3)}`;
  return `$${amount.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}
