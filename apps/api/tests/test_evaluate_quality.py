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
            content = json.dumps({"equivalent": True, "missing_or_changed": ""})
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


def test_ollama_run_reports_equivalence(ollama_url):
    provider = evaluate.OllamaProvider("llama3.2", base_url=ollama_url)
    provider.check()
    cases = evaluate.build_cases("balanced", limit=2)
    report = evaluate.run(provider, cases, "balanced", "llama3.2", "ollama")

    summary = report["summary"]
    assert summary["changed"] == 2
    assert summary["equivalence_rate_percentage"] == 100.0
    # 2 answers + 1 judge per changed prompt; judge requests JSON with a schema.
    assert len(FakeOllama.requests) == 6
    assert sum("format" in r for r in FakeOllama.requests) == 2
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
        ('{"equivalent": true, "missing_or_changed": ""}', True),
        ('Sure! {"equivalent": false, "missing_or_changed": "No table."} Done.', False),
        ("I think they are the same.", False),
    ],
)
def test_parse_verdict_tolerates_chatty_small_models(text, expected):
    assert evaluate.parse_verdict(text)["equivalent"] is expected
