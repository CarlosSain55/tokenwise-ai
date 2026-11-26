"""Does compression change the answers? An LLM-judged evaluation.

For each prompt in eval_prompts.json:
  1. compress it (default level: balanced),
  2. ask Claude to answer the original and the compressed prompt,
  3. ask Claude to judge whether the two answers are equivalent for the user.

Costs real API money (3 calls per prompt that changed), so it only runs with --yes.

Usage (from apps/api, with ANTHROPIC_API_KEY set and the `claude` extra installed):
    python scripts/evaluate_quality.py                 # show the plan and cost, no calls
    python scripts/evaluate_quality.py --yes           # run, write reports/quality_eval.json
    python scripts/evaluate_quality.py --yes --level aggressive --limit 5
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.compression import LEVELS, compress
from app.engine.tokenizer import count_tokens

MODEL = "claude-opus-5-5"
HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "reports" / "quality_eval.json"

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "equivalent": {"type": "boolean"},
        "missing_or_changed": {"type": "string"},
    },
    "required": ["equivalent", "missing_or_changed"],
    "additionalProperties": False,
}

JUDGE_INSTRUCTIONS = """You compare two answers to (almost) the same request.
Answer A responds to the ORIGINAL prompt; answer B to a COMPRESSED version of it.
Decide whether B would satisfy the person who wrote the ORIGINAL prompt as well as A:
same requested content, constraints (length, format, language, exclusions) and
correctness. Ignore wording differences and minor style. If B misses or violates
anything the original asked for, it is not equivalent; say what in one sentence."""


def _client():
    try:
        import anthropic
    except ImportError:
        sys.exit('Install the extra first:  pip install -e ".[claude]"')
    return anthropic.Anthropic()


def _text(response) -> str:
    if response.stop_reason == "refusal":
        return "[refused]"
    return "".join(block.text for block in response.content if block.type == "text")


def _create(client, **kwargs):
    # Server-side fallback keeps the run going if a request is declined by safeguards.
    return client.beta.messages.create(
        model=MODEL,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        **kwargs,
    )


def answer(client, prompt: str) -> str:
    return _text(_create(client, max_tokens=4000, messages=[{"role": "user", "content": prompt}]))


def judge(client, original: str, answer_a: str, answer_b: str) -> dict:
    content = f"ORIGINAL PROMPT:\n{original}\n\nANSWER A:\n{answer_a}\n\nANSWER B:\n{answer_b}"
    response = _create(
        client,
        max_tokens=2000,
        system=JUDGE_INSTRUCTIONS,
        output_config={"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
        messages=[{"role": "user", "content": content}],
    )
    text = _text(response)
    if text == "[refused]":
        return {"equivalent": False, "missing_or_changed": "Judge declined to answer."}
    return json.loads(text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--yes", action="store_true", help="Actually call the API.")
    parser.add_argument("--level", choices=LEVELS, default="balanced")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    prompts = json.loads((HERE / "eval_prompts.json").read_text(encoding="utf-8"))
    prompts = prompts[: args.limit] if args.limit else prompts

    cases = []
    for prompt in prompts:
        compressed = compress(prompt, args.level).text
        before = count_tokens(prompt, "gpt-4o")
        after = count_tokens(compressed, "gpt-4o")
        cases.append({"prompt": prompt, "compressed": compressed, "before": before, "after": after})

    changed = [case for case in cases if case["compressed"] != case["prompt"]]
    total_before = sum(c["before"] for c in cases)
    total_after = sum(c["after"] for c in cases)
    print(f"Level: {args.level}  prompts: {len(cases)}  changed by compression: {len(changed)}")
    print(
        f"Tokens (gpt-4o tokenizer): {total_before} -> {total_after} "
        f"({(total_before - total_after) / total_before * 100:.1f}% saved)"
    )
    print(f"API calls needed: {len(changed) * 3} to {MODEL}.")
    if not args.yes:
        print("Dry run only. Re-run with --yes to call the API (this costs money).")
        return

    client = _client()
    results = []
    for number, case in enumerate(changed, start=1):
        print(f"[{number}/{len(changed)}] {case['prompt'][:60]!r}")
        a = answer(client, case["prompt"])
        b = answer(client, case["compressed"])
        verdict = judge(client, case["prompt"], a, b)
        results.append({**case, "answer_original": a, "answer_compressed": b, **verdict})

    equivalent = sum(1 for r in results if r["equivalent"])
    rate = equivalent / len(results) * 100 if results else 100.0
    summary = {
        "model": MODEL,
        "level": args.level,
        "prompts": len(cases),
        "changed": len(changed),
        "token_reduction_percentage": round((total_before - total_after) / total_before * 100, 2),
        "equivalent_answers": equivalent,
        "equivalence_rate_percentage": round(rate, 1),
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps({"summary": summary, "results": results}, indent=2))
    print(json.dumps(summary, indent=2))
    for r in results:
        if not r["equivalent"]:
            print(f"- NOT equivalent: {r['prompt'][:70]!r}: {r['missing_or_changed']}")
    print(f"Full report: {REPORT}")


if __name__ == "__main__":
    main()
