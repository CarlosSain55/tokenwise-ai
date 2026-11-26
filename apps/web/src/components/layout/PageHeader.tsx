import type { ReactNode } from "react";

interface PageHeaderProps {
  kicker?: string;
  title: string;
  description: string;
  actions?: ReactNode;
}

export function PageHeader({
  kicker,
  title,
  description,
  actions,
}: PageHeaderProps) {
  return (
    <div className="page-head">
      <div>
        {kicker && <div className="light-kicker">{kicker}</div>}
        <h1>
          {title}
          <span className="accent-period">.</span>
        </h1>
        <p>{description}</p>
      </div>
      {actions}
    </div>
  );
}
