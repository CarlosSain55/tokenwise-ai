"""The free (Ollama) evaluation path, tested against a stand-in Ollama server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib import util
from pathlib import Path
from typing import ClassVar

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_quality.py"
spec = util.spec_from_file_location("evaluate_quality", SCRIPT)
evaluate = util.module_from_spec(spec)
spec.loader.exec_module(evaluate)


class FakeOllama(BaseHTTPRequestHandler):
    requests: ClassVar[list[dict]] = []
    models: ClassVar[list[str]] = ["llama3.2:latest"]

    def log_message(self, *args):
        pass

    def _send(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, {"models": [{"name": name} for name in self.models]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.requests.append(body)
        if body["model"] not in {m.split(":")[0] for m in self.models}:
            self._send(404, {"error": "model not found"})
            return
        if "format" in body:  # judge call
            content = json.dumps({"satisfied": True, "unmet_requirement": ""})
        else:
            content = "An answer."
        self._send(200, {"message": {"role": "assistant", "content": content}})


@pytest.fixture
def ollama_url():
    FakeOllama.requests = []
    server = HTTPServer(("127.0.0.1", 0), FakeOllama)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_ollama_run_judges_both_answers_against_original(ollama_url):
    provider = evaluate.OllamaProvider("llama3.2", base_url=ollama_url)
    provider.check()
    cases = evaluate.build_cases("balanced", limit=2)
    report = evaluate.run(provider, cases, "balanced", "llama3.2", "ollama")

    summary = report["summary"]
    assert summary["changed"] == 2
    assert summary["original_pass_rate"] == summary["compressed_pass_rate"] == 100.0
    assert summary["regressions"] == 0
    # 2 answers + 2 checks per changed prompt; checks request JSON with a schema.
    assert len(FakeOllama.requests) == 8
    judged = [r for r in FakeOllama.requests if "format" in r]
    assert len(judged) == 4
    # Both answers are judged against the ORIGINAL prompt, never the compressed one.
    originals = [case["prompt"] for case in cases]
    for request in judged:
        content = request["messages"][-1]["content"]
        assert any(f"REQUEST:\n{original}" in content for original in originals)
    assert all(r["stream"] is False for r in FakeOllama.requests)


def test_missing_model_gives_pull_hint(ollama_url):
    provider = evaluate.OllamaProvider("mistral", base_url=ollama_url)
    with pytest.raises(evaluate.ProviderError, match="ollama pull mistral"):
        provider.check()


def test_unreachable_ollama_gives_install_hint():
    provider = evaluate.OllamaProvider("llama3.2", base_url="http://127.0.0.1:9")
    with pytest.raises(evaluate.ProviderError, match="ollama.com"):
        provider.chat("hi")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"satisfied": true, "unmet_requirement": ""}', True),
        ('Sure! {"satisfied": false, "unmet_requirement": "No table."} Done.', False),
        ("I think they are the same.", False),
    ],
)
def test_parse_verdict_tolerates_chatty_small_models(text, expected):
    assert evaluate.parse_verdict(text)["satisfied"] is expected


class ScriptedJudge:
    """Returns canned JSON replies in order (for verify_failure)."""

    def __init__(self, *replies: dict):
        self.replies = [json.dumps(reply) for reply in replies]

    def chat(self, prompt, system=None, schema=None):
        return self.replies.pop(0)


ANSWER = "Hujan jatuh dari langit biru\nMembawa kelembaban yang segar"


def test_verify_overturns_rule_claim_whose_evidence_is_not_in_answer():
    judge = ScriptedJudge({"violated": True, "kind": "breaks_rule", "evidence": "daun hijau"})
    verdict = evaluate.verify_failure(judge, "Jangan guna 'daun'.", ANSWER, "Jangan guna 'daun'.")
    assert verdict["satisfied"] is True and verdict["overturned"] is True


def test_verify_keeps_rule_claim_with_real_evidence():
    judge = ScriptedJudge({"violated": True, "kind": "breaks_rule", "evidence": "langit biru"})
    verdict = evaluate.verify_failure(judge, "Jangan sebut langit.", ANSWER, "Jangan sebut langit.")
    assert verdict["satisfied"] is False and verdict["overturned"] is False


def test_verify_keeps_missing_content_claims():
    judge = ScriptedJudge({"violated": True, "kind": "missing", "evidence": ""})
    verdict = evaluate.verify_failure(judge, "Beri contoh.", ANSWER, "Beri contoh.")
    assert verdict["satisfied"] is False


def test_verify_overturns_when_verifier_disagrees():
    judge = ScriptedJudge({"violated": False, "kind": "missing", "evidence": ""})
    assert evaluate.verify_failure(judge, "x", ANSWER, "x")["satisfied"] is True
