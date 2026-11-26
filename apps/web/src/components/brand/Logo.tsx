import Link from "next/link";

interface LogoProps {
  light?: boolean;
  href?: string;
}

/** Original TokenWise mark: four compressed data strokes. */
export function Logo({ light = false, href = "/" }: LogoProps) {
  return (
    <Link
      href={href}
      className={`brand ${light ? "brand-light" : ""}`}
      aria-label="TokenWise AI home"
    >
      <span className="brand-symbol" aria-hidden="true">
        <svg viewBox="0 0 40 40" width="33" height="33" fill="none">
          <rect
            x="1"
            y="1"
            width="38"
            height="38"
            rx="11"
            stroke="currentColor"
            strokeOpacity=".22"
          />
          <path
            d="M9 13h22M13 20h14M17 27h6"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="30" cy="27" r="3" fill="#ff713f" />
        </svg>
      </span>
      <span className="brand-name">
        tokenwise<span className="brand-ai">.ai</span>
      </span>
    </Link>
  );
}
