"""Automated algorithm test suite for the prompt optimizer.

Runs every labelled case in ``algorithm_cases.json`` through the real optimizer
(``analyze_prompt``: compression, Jaccard, embeddings, BM25 relevance, constraint
checks) and verifies the expected behaviour. Writes a report and exits with code 1
if any check fails, so it can run in CI.

Every case also gets the universal safety checks:
  * tokens never increase (ignoring the opt-in concise line),
  * fenced code blocks come back byte-for-byte identical,
  * the output is never empty.

Usage (from apps/api):
    python scripts/algorithm_suite.py                 # embeddings if installed
    python scripts/algorithm_suite.py --no-semantic   # lexical only (deterministic)
    python scripts/algorithm_suite.py --model gpt-4o --report-dir reports
"""

import argparse
import html
import json
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine import semantic
from app.engine.models import DEFAULT_MODEL
from app.features.optimization.schemas import OptimizationRequest, OptimizationResponse
from app.features.optimization.service import analyze_prompt

HERE = Path(__file__).resolve().parent
CASES = HERE / "algorithm_cases.json"
REPORT_DIR = HERE.parent / "reports"

TECHNIQUES = {
    "deduplication": "Rule-based deduplication",
    "jaccard": "Jaccard similarity",
    "embeddings": "Sentence-embedding cosine similarity",
    "bm25": "BM25 relevance",
    "constraints": "Constraint validation",
}

_FENCED = re.compile(r"^(```|~~~)[^\n]*\n.*?^\1[ \t]*$", re.MULTILINE | re.DOTALL)


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class CaseResult:
    id: str
    technique: str
    title: str
    level: str
    status: str  # passed | failed | skipped
    original_tokens: int = 0
    optimized_tokens: int = 0
    reduction_percentage: float = 0.0
    duration_ms: float = 0.0
    checks: list[Check] = field(default_factory=list)
    prompt: str = ""
    optimized_text: str = ""
    skip_reason: str = ""


# --------------------------------------------------------------------------- checks


def _sentence(result: OptimizationResponse, needle: str):
    if result.relevance is None:
        return None
    return next((s for s in result.relevance.sentences if needle in s.text), None)


def _universal_checks(case: dict, result: OptimizationResponse) -> list[Check]:
    base_tokens = result.optimized_tokens - result.concise_instruction_tokens
    checks = [
        Check(
            "tokens never increase",
            base_tokens <= result.original_tokens,
            f"{result.original_tokens} -> {base_tokens}",
        ),
        Check("output not empty", bool(result.optimized_text.strip())),
    ]
    code_blocks = [m.group(0) for m in _FENCED.finditer(case["prompt"])]
    if code_blocks:
        missing = [block for block in code_blocks if block not in result.optimized_text]
        checks.append(
            Check(
                "code blocks unchanged",
                not missing,
                f"{len(code_blocks) - len(missing)}/{len(code_blocks)} blocks identical",
            )
        )
    return checks


def _expected_checks(expect: dict, result: OptimizationResponse) -> list[Check]:
    text = result.optimized_text
    rules = {change.rule for change in result.changes}
    checks: list[Check] = []

    for needle in expect.get("contains", []):
        checks.append(Check(f"keeps {needle!r}", needle in text))
    for needle in expect.get("not_contains", []):
        checks.append(Check(f"removes {needle!r}", needle not in text))
    for needle, count in expect.get("count", {}).items():
        actual = text.count(needle)
        checks.append(Check(f"{needle!r} appears {count}x", actual == count, f"found {actual}x"))
    if expect.get("unchanged"):
        checks.append(Check("prompt left unchanged", text == result.original_text))
    for rule in expect.get("rules", []):
        checks.append(Check(f"rule {rule} applied", rule in rules, f"applied: {sorted(rules)}"))
    for rule in expect.get("no_rules", []):
        checks.append(Check(f"rule {rule} not applied", rule not in rules))
    if "min_reduction" in expect:
        checks.append(
            Check(
                f"saves >= {expect['min_reduction']}% tokens",
                result.reduction_percentage >= expect["min_reduction"],
                f"saved {result.reduction_percentage}%",
            )
        )

    for pair in expect.get("similar", []):
        first, second = pair["lines"]
        found = next(
            (
                m
                for m in result.similarity_matches
                if (m.first_line, m.second_line) == (first, second) and m.method == pair["method"]
            ),
            None,
        )
        ok = found is not None and found.opposite_meaning_risk == pair["opposite"]
        detail = (
            f"score {found.score}, opposite risk {found.opposite_meaning_risk}"
            if found
            else "no matching hint"
        )
        label = f"{pair['method']} hint for lines {first}-{second}"
        if pair["opposite"]:
            label += " (opposite meaning flagged)"
        checks.append(Check(label, ok, detail))

    for needle in expect.get("flagged", []):
        sentence = _sentence(result, needle)
        checks.append(
            Check(
                f"flags {needle!r} as off-topic",
                sentence is not None and sentence.role == "low_relevance",
                f"role: {sentence.role if sentence else 'not found'}",
            )
        )
    for needle in expect.get("not_flagged", []):
        sentence = _sentence(result, needle)
        checks.append(
            Check(
                f"does not flag {needle!r}",
                sentence is not None and sentence.role != "low_relevance",
                f"role: {sentence.role if sentence else 'not found'}",
            )
        )
    for needle, role in expect.get("roles", {}).items():
        sentence = _sentence(result, needle)
        checks.append(
            Check(
                f"{needle!r} is {role}",
                sentence is not None and sentence.role == role,
                f"role: {sentence.role if sentence else 'not found'}",
            )
        )
    return checks


# --------------------------------------------------------------------------- run


def run_case(case: dict, model: str, semantic_on: bool) -> CaseResult:
    base = CaseResult(
        id=case["id"],
        technique=case["technique"],
        title=case["title"],
        level=case.get("level", "balanced"),
        status="skipped",
        prompt=case["prompt"],
    )
    if case.get("requires_semantic") and not semantic_on:
        base.skip_reason = 'needs sentence embeddings (pip install -e ".[semantic]")'
        return base

    started = time.perf_counter()
    result = analyze_prompt(
        OptimizationRequest(
            prompt=case["prompt"],
            model=model,
            level=base.level,
            concise_answer=case.get("concise_answer", False),
        )
    )
    base.duration_ms = round((time.perf_counter() - started) * 1000, 1)
    base.checks = _universal_checks(case, result) + _expected_checks(case["expect"], result)
    base.status = "passed" if all(check.passed for check in base.checks) else "failed"
    base.original_tokens = result.original_tokens
    base.optimized_tokens = result.optimized_tokens
    base.reduction_percentage = result.reduction_percentage
    base.optimized_text = result.optimized_text
    return base


def bm25_metrics(results: list[CaseResult]) -> dict:
    """Precision/recall of off-topic flagging over the labelled sentences."""
    tp = fp = fn = tn = 0
    for result in results:
        for check in result.checks:
            if check.name.startswith("flags "):
                tp, fn = (tp + 1, fn) if check.passed else (tp, fn + 1)
            elif check.name.startswith("does not flag "):
                tn, fp = (tn + 1, fp) if check.passed else (tn, fp + 1)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": round(precision * 100, 1),
        "recall": round(recall * 100, 1),
    }


def run_suite(
    cases_file: Path = CASES, model: str = DEFAULT_MODEL, use_semantic: bool = True
) -> dict:
    cases = json.loads(Path(cases_file).read_text(encoding="utf-8"))
    if not use_semantic:
        semantic.configure(False, "")
    semantic_on = semantic.get_embedder() is not None
    results = [run_case(case, model, semantic_on) for case in cases]

    techniques = {}
    for key, label in TECHNIQUES.items():
        group = [r for r in results if r.technique == key]
        techniques[key] = {
            "label": label,
            "cases": len(group),
            "passed": sum(r.status == "passed" for r in group),
            "failed": sum(r.status == "failed" for r in group),
            "skipped": sum(r.status == "skipped" for r in group),
        }
    ran = [r for r in results if r.status != "skipped"]
    saved = [r for r in ran if r.optimized_tokens < r.original_tokens]
    summary = {
        "cases": len(results),
        "passed": sum(r.status == "passed" for r in results),
        "failed": sum(r.status == "failed" for r in results),
        "skipped": sum(r.status == "skipped" for r in results),
        "checks": sum(len(r.checks) for r in ran),
        "checks_passed": sum(c.passed for r in ran for c in r.checks),
        "original_tokens": sum(r.original_tokens for r in ran),
        "optimized_tokens": sum(r.optimized_tokens for r in ran),
        "average_reduction_when_saved": round(
            sum(r.reduction_percentage for r in saved) / len(saved), 2
        )
        if saved
        else 0.0,
    }
    return {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "model": model,
        "semantic": semantic_on,
        "summary": summary,
        "techniques": techniques,
        "bm25": bm25_metrics(results),
        "results": [asdict(r) for r in results],
    }


# --------------------------------------------------------------------------- reports


def to_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Algorithm test report",
        "",
        (
            f"Generated {report['generated_at']} · tokenizer `{report['model']}` · "
            f"embeddings {'on' if report['semantic'] else 'off'}"
        ),
        "",
        (
            f"**{s['passed']}/{s['cases']} cases passed**, {s['failed']} failed, "
            f"{s['skipped']} skipped · {s['checks_passed']}/{s['checks']} checks passed"
        ),
        "",
        "| Technique | Cases | Passed | Failed | Skipped |",
        "|---|---|---|---|---|",
    ]
    for t in report["techniques"].values():
        lines.append(
            f"| {t['label']} | {t['cases']} | {t['passed']} | {t['failed']} | {t['skipped']} |"
        )
    b = report["bm25"]
    lines += [
        "",
        (
            f"**BM25 off-topic flagging:** precision {b['precision']}%, recall {b['recall']}% "
            f"(TP {b['true_positives']}, FP {b['false_positives']}, "
            f"FN {b['false_negatives']}, TN {b['true_negatives']})"
        ),
        "",
        (
            f"**Tokens:** {s['original_tokens']} -> {s['optimized_tokens']} across all cases; "
            f"average reduction {s['average_reduction_when_saved']}% where tokens were saved"
        ),
        "",
        "## Cases",
        "",
    ]
    for r in report["results"]:
        mark = {"passed": "PASS", "failed": "FAIL", "skipped": "SKIP"}[r["status"]]
        lines.append(f"### {mark} · {r['id']} ({TECHNIQUES[r['technique']]}, {r['level']})")
        lines.append("")
        lines.append(r["title"])
        lines.append("")
        if r["status"] == "skipped":
            lines += [f"Skipped: {r['skip_reason']}", ""]
            continue
        lines.append(
            f"Tokens {r['original_tokens']} -> {r['optimized_tokens']} "
            f"({r['reduction_percentage']}% saved) · {r['duration_ms']} ms"
        )
        lines.append("")
        for c in r["checks"]:
            detail = f" — {c['detail']}" if c["detail"] else ""
            lines.append(f"- [{'x' if c['passed'] else ' '}] {c['name']}{detail}")
        lines.append("")
    return "\n".join(lines)


def to_html(report: dict) -> str:
    e = html.escape
    s = report["summary"]
    b = report["bm25"]
    tech_rows = "".join(
        f"<tr><td>{e(t['label'])}</td><td>{t['cases']}</td><td class=ok>{t['passed']}</td>"
        f"<td class={'bad' if t['failed'] else ''}>{t['failed']}</td><td>{t['skipped']}</td></tr>"
        for t in report["techniques"].values()
    )
    cards = []
    for r in report["results"]:
        checks = "".join(
            f"<li class={'ok' if c['passed'] else 'bad'}>{'✓' if c['passed'] else '✗'} "
            f"{e(c['name'])}{' — ' + e(c['detail']) if c['detail'] else ''}</li>"
            for c in r["checks"]
        )
        body = (
            f"<p class=muted>Skipped: {e(r['skip_reason'])}</p>"
            if r["status"] == "skipped"
            else (
                f"<p class=muted>{r['original_tokens']} → {r['optimized_tokens']} tokens "
                f"({r['reduction_percentage']}% saved) · {r['duration_ms']} ms</p>"
                f"<ul>{checks}</ul>"
                f"<details><summary>Prompt and result</summary>"
                f"<h4>Before</h4><pre>{e(r['prompt'])}</pre>"
                f"<h4>After</h4><pre>{e(r['optimized_text'])}</pre></details>"
            )
        )
        cards.append(
            f"<article class='case {r['status']}'><header><span class=badge>"
            f"{r['status'].upper()}</span><code>{e(r['id'])}</code>"
            f"<span class=muted>{e(TECHNIQUES[r['technique']])} · {e(r['level'])}</span></header>"
            f"<p>{e(r['title'])}</p>{body}</article>"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Algorithm Test Report</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--ink:#18202a;--muted:#5b6876;--line:#d9dfe6;--ok:#1f7a4a;--bad:#b42318;--skip:#8a6d00}}
@media (prefers-color-scheme:dark){{:root{{--bg:#12171d;--card:#1c242e;--ink:#eef2f6;--muted:#a9b6c3;--line:#334150;--ok:#5fd39a;--bad:#ff8a80;--skip:#f2c94c}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:28px 16px 60px}}h1{{margin:0 0 4px}}
.muted{{color:var(--muted)}}.ok{{color:var(--ok)}}.bad{{color:var(--bad)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:20px 0}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}}
.stat strong{{display:block;font-size:26px}}
table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line)}}
.case{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--ok);border-radius:10px;padding:14px 16px;margin:12px 0}}
.case.failed{{border-left-color:var(--bad)}}.case.skipped{{border-left-color:var(--skip)}}
.case header{{display:flex;flex-wrap:wrap;gap:10px;align-items:center}}
.badge{{font-size:11px;font-weight:700;letter-spacing:.05em}}
.case.passed .badge{{color:var(--ok)}}.case.failed .badge{{color:var(--bad)}}.case.skipped .badge{{color:var(--skip)}}
ul{{margin:6px 0;padding-left:4px;list-style:none}}li{{margin:2px 0}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px}}
summary{{cursor:pointer;color:var(--muted)}}
</style></head><body><main>
<h1>Algorithm test report</h1>
<p class=muted>Generated {e(report["generated_at"])} · tokenizer <code>{e(report["model"])}</code> · embeddings {"on" if report["semantic"] else "off"}</p>
<section class=stats>
<div class=stat><span class=muted>Cases passed</span><strong>{s["passed"]}/{s["cases"]}</strong></div>
<div class=stat><span class=muted>Checks passed</span><strong>{s["checks_passed"]}/{s["checks"]}</strong></div>
<div class=stat><span class=muted>BM25 precision / recall</span><strong>{b["precision"]}% / {b["recall"]}%</strong></div>
<div class=stat><span class=muted>Avg. reduction (when saved)</span><strong>{s["average_reduction_when_saved"]}%</strong></div>
</section>
<table><thead><tr><th>Technique</th><th>Cases</th><th>Passed</th><th>Failed</th><th>Skipped</th></tr></thead>
<tbody>{tech_rows}</tbody></table>
<h2>Cases</h2>
{"".join(cards)}
</main></body></html>
"""


def write_reports(report: dict, directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": directory / "algorithm_suite.json",
        "md": directory / "algorithm_suite.md",
        "html": directory / "algorithm_suite.html",
    }
    paths["json"].write_text(json.dumps(report, indent=2), encoding="utf-8")
    paths["md"].write_text(to_markdown(report), encoding="utf-8")
    paths["html"].write_text(to_html(report), encoding="utf-8")
    return list(paths.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cases", default=str(CASES), help="JSON file of labelled cases.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Tokenizer model id.")
    parser.add_argument("--no-semantic", action="store_true", help="Skip embedding cases.")
    parser.add_argument("--report-dir", default=str(REPORT_DIR), help="Where to write reports.")
    args = parser.parse_args(argv)

    if not args.no_semantic:
        from app.core.config import settings

        semantic.configure(settings.semantic_ranking, settings.semantic_model)
    report = run_suite(Path(args.cases), args.model, use_semantic=not args.no_semantic)
    paths = write_reports(report, Path(args.report_dir))

    s = report["summary"]
    for r in report["results"]:
        mark = {"passed": "PASS", "failed": "FAIL", "skipped": "SKIP"}[r["status"]]
        print(f"  {mark}  {r['technique']:<14} {r['id']}")
        for c in r["checks"]:
            if not c["passed"]:
                print(f"          x {c['name']} ({c['detail']})")
    b = report["bm25"]
    print(
        f"\n{s['passed']}/{s['cases']} cases passed, {s['failed']} failed, {s['skipped']} skipped"
        f" | {s['checks_passed']}/{s['checks']} checks"
        f" | BM25 precision {b['precision']}% recall {b['recall']}%"
    )
    print("Reports: " + ", ".join(str(p) for p in paths))
    return 1 if s["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
