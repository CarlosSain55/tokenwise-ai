"""Does compression hurt the answers? An LLM-judged evaluation.

For each prompt in eval_prompts.json:
  1. compress it (default level: balanced),
  2. ask a model to answer the ORIGINAL and the COMPRESSED prompt,
  3. ask the model to check EACH answer against every requirement of the ORIGINAL prompt.

Compression is safe when compressed prompts pass as often as originals. A *regression*
is a case where the original's answer passes but the compressed one fails. Answers are
never compared with each other: two answers to the same prompt naturally differ.

Providers:
  ollama  (default, FREE) a local model via Ollama: https://ollama.com
          one-time setup:  ollama pull llama3.2
  claude  (paid, optional) Anthropic API; needs ANTHROPIC_API_KEY and the `claude` extra

Usage (from apps/api):
    python scripts/evaluate_quality.py                      # plan only, no model calls
    python scripts/evaluate_quality.py --yes                # free local run (Ollama)
    python scripts/evaluate_quality.py --yes --model qwen2.5:7b --limit 5
    python scripts/evaluate_quality.py --yes --provider claude   # paid
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.brevity import add_concise_instruction
from app.engine.compression import LEVELS, compress
from app.engine.tokenizer import count_tokens

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "reports" / "quality_eval.json"

DEFAULT_MODELS = {"ollama": "llama3.2", "claude": "claude-opus-5-5"}
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
INSTALL_HINT = "Install Ollama from https://ollama.com and make sure it is running."
CALLS_PER_CASE = 4  # two answers + two checks

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "satisfied": {"type": "boolean"},
        "unmet_requirement": {"type": "string"},
    },
    "required": ["satisfied", "unmet_requirement"],
    "additionalProperties": False,
}

JUDGE_INSTRUCTIONS = """You check whether an ANSWER fulfils a REQUEST.
Only requirements that are actually written in the REQUEST count. Check that the
answer does the requested task, follows each stated constraint, and is broadly correct.
A short answer is fine if it covers what was asked. Do not invent extra requirements,
do not penalize style or length unless the REQUEST sets one, and do not expect the
answer to repeat the request.
Set "satisfied" to true if every written requirement is met. Otherwise set it to false
and quote the unmet requirement from the REQUEST in "unmet_requirement".
Reply only with JSON."""


class ProviderError(RuntimeError):
    """A model provider is missing, unreachable or misconfigured."""


class OllamaProvider:
    """Free local models through Ollama's HTTP API (no key, no cost)."""

    def __init__(self, model: str, base_url: str = OLLAMA_URL, timeout: float = 600):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, path: str, body: dict | None = None, timeout: float | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            self.base_url + path, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise ProviderError(
                    f"Model '{self.model}' is not downloaded. Run:  ollama pull {self.model}"
                ) from error
            detail = error.read().decode("utf-8", "replace")[:300]
            raise ProviderError(f"Ollama error {error.code}: {detail}") from error
        except (urllib.error.URLError, ConnectionError, TimeoutError) as error:
            raise ProviderError(
                f"Cannot reach Ollama at {self.base_url}. {INSTALL_HINT}"
            ) from error

    def check(self) -> None:
        """Fail early with a helpful message if Ollama or the model is missing."""
        tags = self._request("/api/tags", timeout=10)
        names = {m.get("name", "") for m in tags.get("models", [])}
        if not any(name == self.model or name.split(":")[0] == self.model for name in names):
            raise ProviderError(
                f"Model '{self.model}' is not downloaded. Run:  ollama pull {self.model}"
            )

    def chat(self, prompt: str, system: str | None = None, schema: dict | None = None) -> str:
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": prompt})
        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0},
        }
        if schema:
            body["format"] = schema  # Ollama structured outputs
        return self._request("/api/chat", body).get("message", {}).get("content", "")


class ClaudeProvider:
    """Paid, optional: Anthropic API (needs ANTHROPIC_API_KEY)."""

    def __init__(self, model: str):
        try:
            import anthropic
        except ImportError:
            raise ProviderError('Install the extra first:  pip install -e ".[claude]"') from None
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ProviderError("Set ANTHROPIC_API_KEY to use --provider claude.")
        self.model = model
        self.client = anthropic.Anthropic()

    def check(self) -> None:
        return None

    def chat(self, prompt: str, system: str | None = None, schema: dict | None = None) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": 4000,
            "messages": [{"role": "user", "content": prompt}],
            # Server-side fallback keeps the run going if safeguards decline a request.
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }
        if system:
            kwargs["system"] = system
        if schema:
            kwargs["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
        response = self.client.beta.messages.create(**kwargs)
        if response.stop_reason == "refusal":
            return "[refused]"
        return "".join(block.text for block in response.content if block.type == "text")


def parse_verdict(text: str) -> dict:
    """Accept clean JSON or JSON wrapped in extra text (small local models)."""
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start : end + 1]) if start != -1 and end > start else {}
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict) or not isinstance(data.get("satisfied"), bool):
        return {"satisfied": False, "unmet_requirement": f"Unparseable verdict: {text[:200]}"}
    return {
        "satisfied": data["satisfied"],
        "unmet_requirement": str(data.get("unmet_requirement", "")),
    }


def check_answer(provider, request: str, answer: str) -> dict:
    """Does `answer` meet every requirement of `request` (always the ORIGINAL prompt)?"""
    content = f"REQUEST:\n{request}\n\nANSWER:\n{answer}"
    text = provider.chat(content, system=JUDGE_INSTRUCTIONS, schema=JUDGE_SCHEMA)
    if text == "[refused]":
        return {"satisfied": False, "unmet_requirement": "Judge declined to answer."}
    return parse_verdict(text)


def build_cases(
    level: str,
    limit: int | None,
    instruction: str | None = None,
    prompts_file: Path = HERE / "eval_prompts.json",
    concise: bool | None = None,
) -> list[dict]:
    """`concise` adds the concise line (in the prompt's language unless `instruction`)."""
    if concise is None:
        concise = instruction is not None
    prompts = json.loads(Path(prompts_file).read_text(encoding="utf-8"))
    prompts = prompts[:limit] if limit else prompts
    cases = []
    for prompt in prompts:
        compressed = compress(prompt, level).text
        if concise:
            compressed, _ = add_concise_instruction(compressed, instruction)
        cases.append(
            {
                "prompt": prompt,
                "compressed": compressed,
                "before": count_tokens(prompt, "gpt-4o"),
                "after": count_tokens(compressed, "gpt-4o"),
            }
        )
    return cases


def run(
    provider,
    cases: list[dict],
    level: str,
    model: str,
    provider_name: str,
    judge_provider=None,
) -> dict:
    """Answer with `provider`; judge with `judge_provider` (defaults to the same)."""
    judge_provider = judge_provider or provider
    changed = [case for case in cases if case["compressed"] != case["prompt"]]
    results = []
    for number, case in enumerate(changed, start=1):
        print(f"[{number}/{len(changed)}] {case['prompt'][:60]!r}", flush=True)
        answer_original = provider.chat(case["prompt"])
        answer_compressed = provider.chat(case["compressed"])
        # Both answers are judged against the ORIGINAL request.
        original = check_answer(judge_provider, case["prompt"], answer_original)
        compressed = check_answer(judge_provider, case["prompt"], answer_compressed)
        results.append(
            {
                **case,
                "answer_original": answer_original,
                "answer_compressed": answer_compressed,
                "original_passed": original["satisfied"],
                "original_unmet": original["unmet_requirement"],
                "compressed_passed": compressed["satisfied"],
                "compressed_unmet": compressed["unmet_requirement"],
                "regression": original["satisfied"] and not compressed["satisfied"],
            }
        )

    before = sum(c["before"] for c in cases)
    after = sum(c["after"] for c in cases)
    n = len(results)

    def rate(count: int) -> float:
        return round(count / n * 100, 1) if n else 100.0

    original_passed = sum(r["original_passed"] for r in results)
    compressed_passed = sum(r["compressed_passed"] for r in results)
    regressions = sum(r["regression"] for r in results)
    improvements = sum(r["compressed_passed"] and not r["original_passed"] for r in results)
    answers_before = sum(count_tokens(r["answer_original"], "gpt-4o") for r in results)
    answers_after = sum(count_tokens(r["answer_compressed"], "gpt-4o") for r in results)

    def pct(old: int, new: int) -> float:
        return round((old - new) / old * 100, 2) if old else 0.0

    summary = {
        "provider": provider_name,
        "model": model,
        "judge_model": getattr(judge_provider, "model", model),
        "level": level,
        "prompts": len(cases),
        "changed": len(changed),
        "token_reduction_percentage": pct(before, after),
        "answer_tokens_original": answers_before,
        "answer_tokens_compressed": answers_after,
        "answer_token_reduction_percentage": pct(answers_before, answers_after),
        # Prompt + answer, i.e. everything a request is billed for.
        "total_token_reduction_percentage": pct(before + answers_before, after + answers_after),
        "original_pass_rate": rate(original_passed),
        "compressed_pass_rate": rate(compressed_passed),
        "regressions": regressions,
        "improvements": improvements,
    }
    return {"summary": summary, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--yes", action="store_true", help="Actually call the model.")
    parser.add_argument("--provider", choices=["ollama", "claude"], default="ollama")
    parser.add_argument("--model", default=None, help="Model name (default per provider).")
    parser.add_argument(
        "--judge-model",
        default=None,
        help="Separate (usually larger) model for checking answers, e.g. qwen2.5:7b.",
    )
    parser.add_argument("--level", choices=LEVELS, default="balanced")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--concise", action="store_true", help="Also add the concise-answer instruction."
    )
    parser.add_argument("--instruction", default=None, help=argparse.SUPPRESS)
    parser.add_argument(
        "--prompts",
        default=str(HERE / "eval_prompts.json"),
        help="JSON list of prompts (e.g. scripts/eval_prompts_ms.json for Bahasa Melayu).",
    )
    parser.add_argument("--report", default=str(REPORT), help="Where to write the JSON report.")
    args = parser.parse_args()
    model = args.model or DEFAULT_MODELS[args.provider]

    cases = build_cases(
        args.level, args.limit, args.instruction, Path(args.prompts), concise=args.concise
    )
    changed = sum(1 for c in cases if c["compressed"] != c["prompt"])
    before = sum(c["before"] for c in cases)
    after = sum(c["after"] for c in cases)
    saved = (before - after) / before * 100 if before else 0
    cost = "free, runs on this computer" if args.provider == "ollama" else "PAID API calls"
    print(f"Level: {args.level}  prompts: {len(cases)}  changed by compression: {changed}")
    print(f"Tokens (gpt-4o tokenizer): {before} -> {after} ({saved:.1f}% saved)")
    print(f"Model calls needed: {changed * CALLS_PER_CASE} to {args.provider}:{model} ({cost}).")
    if not args.yes:
        print("Plan only. Re-run with --yes to evaluate.")
        return

    try:
        provider = OllamaProvider(model) if args.provider == "ollama" else ClaudeProvider(model)
        provider.check()
        judge_provider = None
        if args.judge_model and args.judge_model != model:
            judge_provider = (
                OllamaProvider(args.judge_model)
                if args.provider == "ollama"
                else ClaudeProvider(args.judge_model)
            )
            judge_provider.check()
        report = run(provider, cases, args.level, model, args.provider, judge_provider)
    except ProviderError as error:
        sys.exit(f"Error: {error}")

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = report["summary"]
    print(json.dumps(summary, indent=2))
    print(
        f"\nOriginal prompts passed {summary['original_pass_rate']}%, compressed "
        f"{summary['compressed_pass_rate']}%. Regressions caused by compression: "
        f"{summary['regressions']}. Answer tokens: {summary['answer_tokens_original']} -> "
        f"{summary['answer_tokens_compressed']} ({summary['answer_token_reduction_percentage']}%"
        " fewer)."
    )
    for r in report["results"]:
        if r["regression"]:
            print(f"- REGRESSION: {r['prompt'][:70]!r}: {r['compressed_unmet']}")
    print(f"Full report: {report_path}")


if __name__ == "__main__":
    main()
