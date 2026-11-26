import type { ReactNode } from "react";

export interface Metric {
  label: string;
  value: ReactNode;
  note?: ReactNode;
  /** Visually emphasise the metric (e.g. tokens saved). */
  highlight?: boolean;
}

export function MetricGrid({ metrics }: { metrics: Metric[] }) {
  return (
    <div className="metrics-grid">
      {metrics.map(({ label, value, note, highlight }) => (
        <div key={label} className={highlight ? "metric-saved" : undefined}>
          <span>{label}</span>
          <strong>{value}</strong>
          {note && <small>{note}</small>}
        </div>
      ))}
    </div>
  );
}
