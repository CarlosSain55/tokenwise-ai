"""Runs the labelled algorithm suite (scripts/algorithm_cases.json) as part of pytest.

Embeddings are off in tests, so the embedding cases are skipped here; run
``python scripts/algorithm_suite.py`` to include them and to write the reports.
"""

import json
from importlib import util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "algorithm_suite.py"
spec = util.spec_from_file_location("algorithm_suite", SCRIPT)
suite = util.module_from_spec(spec)
spec.loader.exec_module(suite)

CASES = json.loads(suite.CASES.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_case(case):
    result = suite.run_case(case, "gpt-4o-mini", semantic_on=False)
    if result.status == "skipped":
        pytest.skip(result.skip_reason)
    failed = [f"{c.name} ({c.detail})" for c in result.checks if not c.passed]
    assert not failed, failed


def test_every_technique_has_cases():
    covered = {case["technique"] for case in CASES}
    assert covered == set(suite.TECHNIQUES)


def test_reports_are_written(tmp_path):
    report = suite.run_suite(use_semantic=False)
    paths = suite.write_reports(report, tmp_path)
    assert {p.name for p in paths} == {
        "algorithm_suite.json",
        "algorithm_suite.md",
        "algorithm_suite.html",
    }
    assert report["summary"]["failed"] == 0
    assert "Algorithm test report" in (tmp_path / "algorithm_suite.html").read_text("utf-8")


def test_a_broken_expectation_fails(tmp_path):
    bad = [dict(CASES[0], expect={"contains": ["text that is not in the prompt"]})]
    cases_file = tmp_path / "cases.json"
    cases_file.write_text(json.dumps(bad), encoding="utf-8")
    report = suite.run_suite(cases_file, use_semantic=False)
    assert report["summary"]["failed"] == 1
    assert (
        suite.main(["--cases", str(cases_file), "--no-semantic", "--report-dir", str(tmp_path)])
        == 1
    )
