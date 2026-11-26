import { clampPercent, formatPercent } from "@/lib/format";

interface ProgressBarProps {
  /** Percentage, clamped to 0–100. */
  value: number;
  /** Optional heading shown above the bar together with the value. */
  label?: string;
  size?: "sm" | "md";
}

export function ProgressBar({ value, label, size = "md" }: ProgressBarProps) {
  const percent = clampPercent(value);

  return (
    <div className="progress">
      {label && (
        <div className="progress-label">
          <strong>{label}</strong>
          <strong>{formatPercent(percent)}</strong>
        </div>
      )}
      <div
        className={`progress-track progress-${size}`}
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(percent)}
      >
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
