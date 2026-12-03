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


def test_diagrams_for_a_project_without_architecture(tmp_path, monkeypatch):
    import shutil

    import arch

    (tmp_path / "model").mkdir()
    root = Path(__file__).resolve().parent.parent
    for f in ("00_needs.sysml", "05_sources.sysml", "10_use_cases.sysml", "20_system_requirements.sysml"):
        shutil.copy(root / "model" / f, tmp_path / "model" / f)
    monkeypatch.setenv("SPECFLOW_ROOT", str(tmp_path))
    slugs = [s for s, _t, _d, _m in arch.build_diagrams()]
    assert slugs == ["05_needs_use_cases", "06_needs_l1", "07_use_cases_l1", "09_full_trace"]
    import tracecheck

    info, links, allocated = tracecheck.load_model()
    full = {s: m for s, _t, _d, m in arch.build_diagrams()}["09_full_trace"]
    assert all(f"|{v}|" in full for _a, v, _b in links)
    linked = {n for a, _v, b in links for n in (a, b)}
    assert set(arch.orphans(info, links, allocated)) == set(info) - linked


def test_agent_docs_install_without_overwriting(tmp_path):
    import install_agent_docs as iad

    written, skipped = iad.install(tmp_path)
    assert len(written) == 2 and not skipped
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert "{{" not in text and "SPDX" not in text and str(tmp_path) in text
    assert (tmp_path / ".github/skills/specflow/SKILL.md").read_text(encoding="utf-8").startswith("---\nname: specflow")
    (tmp_path / "AGENTS.md").write_text("mine", encoding="utf-8")
    written, skipped = iad.install(tmp_path)
    assert not written and len(skipped) == 2 and (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "mine"
    assert len(iad.install(tmp_path, force=True)[0]) == 2


def test_scope_status_excludes_deferred_elements_from_rules(tmp_path, monkeypatch):
    import shutil

    import tracecheck

    (tmp_path / "model").mkdir()
    (tmp_path / "decisions").mkdir()
    root = Path(__file__).resolve().parent.parent
    for f in ("00_needs.sysml", "05_sources.sysml"):
        shutil.copy(root / "model" / f, tmp_path / "model" / f)
    monkeypatch.setenv("SPECFLOW_ROOT", str(tmp_path))
    need = tmp_path / "model/00_needs.sysml"
    text = need.read_text(encoding="utf-8")
    base = {x["element"] for x in tracecheck.evaluate(("needs",))["violations"]}
    assert "N-001" in base
    marker = "requirement <'N-001'> TurnRequirementsIntoDesign : Need {"
    need.write_text(text.replace(marker, marker + '\n        attribute scopeStatus = "deferred";\n        attribute scopeDecision = "DL-001";'),
                    encoding="utf-8")
    bad = tracecheck.evaluate(("needs", "model"))
    assert any(v["rule"] == "scope-decision" and v["element"] == "N-001" for v in bad["violations"])
    (tmp_path / "decisions/model.md").write_text("## DL-001\n- type: qa\n", encoding="utf-8")
    ok = tracecheck.evaluate(("needs", "model"))
    assert "N-001" not in {x["element"] for x in ok["violations"]}
    assert ok["scoped_out"] == [{"element": "N-001", "status": "deferred", "decision": "DL-001"}]


def test_ingest_manifest_and_inventory(tmp_path):
    import json

    import ingest

    (tmp_path / "model").mkdir()
    (tmp_path / "docs/sources").mkdir(parents=True)
    (tmp_path / "docs/sources/brief.md").write_text("hello", encoding="utf-8")
    (tmp_path / "docs/sources/other.md").write_text("x", encoding="utf-8")
    (tmp_path / "docs/sources/pic.png").write_bytes(b"\x89PNG")
    (tmp_path / "model/05_sources.sysml").write_text(
        'package S { item <\'SRC-001\'> A : RequirementSource { attribute :>> reference = "docs/sources/brief.md"; }\n'
        'item <\'SRC-002\'> N : RequirementSource { attribute :>> reference = "ISO 27001"; }\n'
        'item <\'SRC-003\'> G : RequirementSource { attribute :>> reference = "docs/sources/gone.pdf"; } }', encoding="utf-8")
    files = {e["path"]: e for e in ingest.run(ws_root=tmp_path)}
    assert files["docs/sources/brief.md"]["status"] == "ok" and files["docs/sources/pic.png"]["status"] == "unsupported"
    assert (tmp_path / files["docs/sources/brief.md"]["output"]).read_text(encoding="utf-8") == "hello"
    assert json.loads((tmp_path / ".specflow/ingest/manifest.json").read_text())["files"]
    assert ingest.run(ws_root=tmp_path)[0].get("cached")
    inv = ingest.inventory(ws_root=tmp_path)
    assert inv["cited"] == {"docs/sources/brief.md": ["SRC-001"]}
    assert inv["uncited"] == ["docs/sources/other.md", "docs/sources/pic.png"]
    assert inv["missing"] == {"SRC-003": "docs/sources/gone.pdf"} and inv["external"] == ["SRC-002"]


def test_smoke_flags_unsuitable_confirmation_settings():
    import smoke

    bad = smoke.confirm_settings({"env": {}, "timeout": None})
    assert {lvl for lvl, _m in bad} == {"warn"} and len(bad) == 3
    good = {"env": {"SPECFLOW_ROOT": "/w", "SPECFLOW_CONFIRM_MODE": "oob"}, "timeout": 360000}
    assert smoke.confirm_settings(good) == []
    short = {"env": {"SPECFLOW_ROOT": "/w", "SPECFLOW_CONFIRM_MODE": "oob"}, "timeout": 120000}
    assert [lvl for lvl, _m in smoke.confirm_settings(short)] == ["fail"]


def test_installed_skill_front_matter_quotes_the_description(tmp_path):
    import install_agent_docs as iad

    iad.install(tmp_path)
    head = (tmp_path / ".github/skills/specflow/SKILL.md").read_text(encoding="utf-8").split("---")[1]
    desc = next(ln for ln in head.splitlines() if ln.startswith("description:")).removeprefix("description: ")
    # a plain YAML scalar must not contain ': '; the value is double-quoted instead
    assert desc.startswith('"') and desc.endswith('"') and '"' not in desc[1:-1]
