import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Check,
  Fingerprint,
  Layers3,
  ScanSearch,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { MarketingNavbar } from "@/components/layout/MarketingNavbar";
import { Logo } from "@/components/brand/Logo";

export function LandingPage() {
  return (
    <>
      <section className="landing-hero" id="top">
        <div className="hero-noise" aria-hidden="true" />
        <div className="planet-scene" aria-hidden="true">
          <div className="planet-glow" />
          <div className="planet-orb" />
        </div>
        <MarketingNavbar />
        <div className="wrap hero-inner">
          <div className="eyebrow">
            <span className="eyebrow-line" /> INTELLIGENT PROMPT OPTIMIZATION
          </div>
          <h1>
            Every token
            <br />
            <span>matters.</span>
          </h1>
          <p className="hero-copy">
            Less noise. More signal. Make every AI request leaner without losing
            what matters.
          </p>
          <div className="hero-actions">
            <Link href="/optimizer" className="button-white">
              Start optimizing <ArrowUpRight size={17} />
            </Link>
            <a href="#how-it-works" className="button-ghost">
              Explore the engine <ArrowRight size={17} />
            </a>
          </div>
          <div className="hero-facts">
            <span>
              <Check size={15} /> Open-source approach
            </span>
            <span>
              <Check size={15} /> Built for developers
            </span>
            <span>
              <Check size={15} /> Run locally
            </span>
          </div>
        </div>
        <div className="wrap hero-bottom">
          <span>DESIGNED FOR DEVELOPERS</span>
          <a href="#how-it-works">
            SCROLL TO EXPLORE <ArrowDown size={15} />
          </a>
          <span>V0.1 — LOCAL FIRST</span>
        </div>
      </section>
      <section className="landing-light" id="how-it-works">
        <div className="wrap">
          <div className="section-kicker">
            <span className="kicker-dot" /> THE INTELLIGENT WORKFLOW
          </div>
          <div className="section-heading">
            <h2>
              Smaller context.
              <br />
              <em>Smarter decisions.</em>
            </h2>
            <p>
              TokenWise analyzes your instructions, detects duplication, and
              compares token counts — all while making changes transparent.
            </p>
          </div>
          <div className="process-grid">
            {[
              {
                no: "01",
                title: "Analyze",
                text: "Measure the original input using a compatible tokenizer.",
                icon: ScanSearch,
              },
              {
                no: "02",
                title: "Optimize",
                text: "Remove duplicates and filler, flag off-topic sentences; keep instructions and rules.",
                icon: Layers3,
              },
              {
                no: "03",
                title: "Verify",
                text: "Compare before and after. Review changes before using them.",
                icon: ShieldCheck,
              },
            ].map(({ no, title, text, icon: Icon }) => (
              <div className="process-card" key={no}>
                <div className="process-icon">
                  <Icon size={21} />
                </div>
                <span className="process-number">{no} / 03</span>
                <h3>{title}</h3>
                <p>{text}</p>
                <ArrowUpRight className="process-arrow" size={19} />
              </div>
            ))}
          </div>
        </div>
      </section>
      <section className="landing-dark-band" id="principles">
        <div className="wrap band-grid">
          <div>
            <div className="section-kicker band-kicker">
              <span className="kicker-dot" /> WHY WE BUILD
            </div>
            <h2>
              Not shorter
              <br />
              at any cost.
            </h2>
            <p>
              Less input is useful only when the important meaning stays intact.
              That is our design principle, from day one.
            </p>
            <Link href="/optimizer" className="button-white">
              Try the workspace <ArrowUpRight size={16} />
            </Link>
          </div>
          <div className="principle-list">
            <div>
              <Fingerprint />
              <span>Meaning first</span>
              <small>Never knowingly delete critical instructions.</small>
            </div>
            <div>
              <Sparkles />
              <span>Transparent results</span>
              <small>See exactly what changed.</small>
            </div>
            <div>
              <ShieldCheck />
              <span>Local by default</span>
              <small>
                Your keys and prompts aren&apos;t required to test the MVP.
              </small>
            </div>
          </div>
        </div>
      </section>
      <footer className="landing-footer wrap">
        <Logo />
        <p>Understand your context. Own your tokens.</p>
        <span>© 2026 TokenWise AI · Experimental MVP</span>
      </footer>
    </>
  );
}
