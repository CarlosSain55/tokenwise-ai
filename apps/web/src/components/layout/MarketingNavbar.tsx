import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { Logo } from "@/components/brand/Logo";

export function MarketingNavbar() {
  return (
    <header className="marketing-nav wrap">
      <Logo light />
      <nav aria-label="Main navigation" className="marketing-links">
        <a href="#how-it-works">How it works</a>
        <a href="#principles">Why TokenWise</a>
        <Link href="/context">Context Selection</Link>
      </nav>
      <Link className="nav-action" href="/optimizer">
        Open workspace <ArrowUpRight size={15} />
      </Link>
    </header>
  );
}
