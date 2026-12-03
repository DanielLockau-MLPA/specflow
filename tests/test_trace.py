# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from tracecheck import check, load_model, load_scenarios

INFO = {i: ("x", "") for i in ["N-001", "N-002", "UC-01", "SR-001", "DR-001"]}
LINKS = [("UC-01", "covers", "N-001"), ("UC-01", "exercises", "SR-001"),
         ("SR-001", "derives", "N-001"), ("DR-001", "derives", "SR-001")]


def rules(stage, links=LINKS, allocated=frozenset({"DR-001"}), scenarios=()):
    return {(v["rule"], v["element"]) for v in check(stage, INFO, links, allocated, list(scenarios))}


def test_uncovered_need_is_reported():
    assert ("need-covered", "N-002") in rules("needs")


def test_model_orphans_are_reported():
    assert rules("model", links=[], allocated=frozenset()) >= {
        ("usecase-exercises", "UC-01"), ("l1-derives-need", "SR-001"),
        ("l2-derives-l1", "DR-001"), ("l2-allocated", "DR-001")}


def test_spec_gaps_are_reported():
    sc = [{"file": "f", "line": 1, "name": "a", "tags": ["SR-999"]},
          {"file": "f", "line": 2, "name": "b", "tags": ["wip"]}]
    got = rules("spec", scenarios=sc)
    assert ("tag-valid", "SR-999") in got
    assert ("scenario-tagged", "f:2") in got
    assert ("requirement-verified", "SR-001") in got and ("requirement-verified", "DR-001") in got


def test_project_model_and_specs_are_trace_complete():
    info, links, allocated = load_model()
    scenarios = load_scenarios()
    for stage in ("needs", "model", "spec"):
        assert check(stage, info, links, allocated, scenarios) == []


def test_coverage_report_is_complete_and_deterministic():
    import json

    from coverage_report import build, markdown

    a, b = build(), build()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert {r["level"].split(" (")[0] for r in a["levels"]} >= {"need", "use case", "L1 requirement", "L2 requirement", "design element", "scenario"}
    assert set(a["gates"]) == {"G1", "G2", "G3", "G4"}
    assert "## Gaps" in markdown(a)


def test_partial_model_without_later_stage_files_loads(tmp_path, monkeypatch):
    import shutil

    (tmp_path / "model").mkdir()
    root = Path(__file__).resolve().parent.parent
    for f in ("00_needs.sysml", "05_sources.sysml"):
        shutil.copy(root / "model" / f, tmp_path / "model" / f)
    monkeypatch.setenv("SPECFLOW_ROOT", str(tmp_path))
    info, _links, allocated = load_model()
    assert any(i.startswith("N-") for i in info) and not allocated


def test_generated_docs_go_to_the_workspace_not_the_code_checkout(tmp_path):
    import subprocess

    root = Path(__file__).resolve().parent.parent
    (tmp_path / "specs/features").mkdir(parents=True)
    (tmp_path / "specs/features/a.feature").write_text("Feature: x\n  Scenario: y\n    Given a thing\n", encoding="utf-8")
    before = (root / "docs/step_vocabulary.md").read_bytes()
    env = {**__import__("os").environ, "SPECFLOW_ROOT": str(tmp_path)}
    r = subprocess.run([sys.executable, str(root / "tools/steps_vocab.py")], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    assert "a thing" in (tmp_path / "docs/step_vocabulary.md").read_text(encoding="utf-8")
    assert (root / "docs/step_vocabulary.md").read_bytes() == before
