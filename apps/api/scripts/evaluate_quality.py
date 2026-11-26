"""Does compression change the answers? An LLM-judged evaluation.

For each prompt in eval_prompts.json:
  1. compress it (default level: balanced),
  2. ask a model to answer the original and the compressed prompt,
  3. ask the model to judge whether the two answers are equivalent for the user.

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

from app.engine.compression import LEVELS, compress
from app.engine.tokenizer import count_tokens

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "reports" / "quality_eval.json"

DEFAULT_MODELS = {"ollama": "llama3.2", "claude": "claude-opus-5-5"}
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
INSTALL_HINT = "Install Ollama from https://ollama.com and make sure it is running."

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
anything the original asked for, it is not equivalent; say what in one sentence.
Reply only with JSON: {"equivalent": true|false, "missing_or_changed": "..."}."""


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
        names = {
            m.get("name", "") for m in self._request("/api/tags", timeout=10).get("models", [])
        }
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
    if not isinstance(data, dict) or not isinstance(data.get("equivalent"), bool):
        return {"equivalent": False, "missing_or_changed": f"Unparseable verdict: {text[:200]}"}
    return {
        "equivalent": data["equivalent"],
        "missing_or_changed": str(data.get("missing_or_changed", "")),
    }


def judge(provider, original: str, answer_a: str, answer_b: str) -> dict:
    content = f"ORIGINAL PROMPT:\n{original}\n\nANSWER A:\n{answer_a}\n\nANSWER B:\n{answer_b}"
    text = provider.chat(content, system=JUDGE_INSTRUCTIONS, schema=JUDGE_SCHEMA)
    if text == "[refused]":
        return {"equivalent": False, "missing_or_changed": "Judge declined to answer."}
    return parse_verdict(text)


def build_cases(level: str, limit: int | None) -> list[dict]:
    prompts = json.loads((HERE / "eval_prompts.json").read_text(encoding="utf-8"))
    prompts = prompts[:limit] if limit else prompts
    cases = []
    for prompt in prompts:
        compressed = compress(prompt, level).text
        cases.append(
            {
                "prompt": prompt,
                "compressed": compressed,
                "before": count_tokens(prompt, "gpt-4o"),
                "after": count_tokens(compressed, "gpt-4o"),
            }
        )
    return cases


def run(provider, cases: list[dict], level: str, model: str, provider_name: str) -> dict:
    changed = [case for case in cases if case["compressed"] != case["prompt"]]
    results = []
    for number, case in enumerate(changed, start=1):
        print(f"[{number}/{len(changed)}] {case['prompt'][:60]!r}", flush=True)
        answer_a = provider.chat(case["prompt"])
        answer_b = provider.chat(case["compressed"])
        verdict = judge(provider, case["prompt"], answer_a, answer_b)
        results.append(
            {**case, "answer_original": answer_a, "answer_compressed": answer_b, **verdict}
        )

    before = sum(c["before"] for c in cases)
    after = sum(c["after"] for c in cases)
    equivalent = sum(1 for r in results if r["equivalent"])
    summary = {
        "provider": provider_name,
        "model": model,
        "level": level,
        "prompts": len(cases),
        "changed": len(changed),
        "token_reduction_percentage": round((before - after) / before * 100, 2) if before else 0,
        "equivalent_answers": equivalent,
        "equivalence_rate_percentage": (
            round(equivalent / len(results) * 100, 1) if results else 100.0
        ),
    }
    return {"summary": summary, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--yes", action="store_true", help="Actually call the model.")
    parser.add_argument("--provider", choices=["ollama", "claude"], default="ollama")
    parser.add_argument("--model", default=None, help="Model name (default per provider).")
    parser.add_argument("--level", choices=LEVELS, default="balanced")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    model = args.model or DEFAULT_MODELS[args.provider]

    cases = build_cases(args.level, args.limit)
    changed = sum(1 for c in cases if c["compressed"] != c["prompt"])
    before = sum(c["before"] for c in cases)
    after = sum(c["after"] for c in cases)
    saved = (before - after) / before * 100 if before else 0
    cost = "free, runs on this computer" if args.provider == "ollama" else "PAID API calls"
    print(f"Level: {args.level}  prompts: {len(cases)}  changed by compression: {changed}")
    print(f"Tokens (gpt-4o tokenizer): {before} -> {after} ({saved:.1f}% saved)")
    print(f"Model calls needed: {changed * 3} to {args.provider}:{model} ({cost}).")
    if not args.yes:
        print("Plan only. Re-run with --yes to evaluate.")
        return

    try:
        provider = OllamaProvider(model) if args.provider == "ollama" else ClaudeProvider(model)
        provider.check()
        report = run(provider, cases, args.level, model, args.provider)
    except ProviderError as error:
        sys.exit(f"Error: {error}")

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    for r in report["results"]:
        if not r["equivalent"]:
            print(f"- NOT equivalent: {r['prompt'][:70]!r}: {r['missing_or_changed']}")
    print(f"Full report: {REPORT}")


if __name__ == "__main__":
    main()
