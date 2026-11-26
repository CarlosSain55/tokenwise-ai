import type { ReactNode } from "react";
import { Info } from "lucide-react";

interface PanelProps {
  kicker?: string;
  title: string;
  /** Right-aligned header content (status icon, tokenizer note, …). */
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}

/** A titled result card used across workspace pages. */
export function Panel({
  kicker,
  title,
  aside,
  children,
  className,
}: PanelProps) {
  return (
    <section
      className={`result-stats ${className ?? ""}`.trim()}
      aria-label={title}
    >
      <div className="metrics-head">
        <div>
          {kicker && <div className="light-kicker">{kicker}</div>}
          <h2>{title}</h2>
        </div>
        {aside}
      </div>
      {children}
    </section>
  );
}

/** Muted informational note with an icon. */
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="result-warning">
      <Info size={18} aria-hidden />
      <div>{children}</div>
    </div>
  );
}
