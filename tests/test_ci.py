# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import approvals
import ci
import specflow_core as core


def run(cwd, *cmd):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("SPECFLOW_TRUST_REF", raising=False)
    r = tmp_path / "r"
    r.mkdir()
    run(r, "git", "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.org"), ("gpg.format", "ssh"), ("commit.gpgsign", "false")):
        run(r, "git", "config", k, v)
    key = tmp_path / "key"
    run(tmp_path, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
    (r / "approvals/keys").mkdir(parents=True)
    (r / "approvals/keys/alice.pub").write_text((tmp_path / "key.pub").read_text())
    (r / "approvals/roles.json").write_text(json.dumps({"alice": ["qa"]}))
    (r / "approvals/gates.json").write_text(json.dumps(
        {"allow_single_person": True, "gates": {"G": {"scope": ["model/"], "roles": ["qa"]}}}))
    (r / "model").mkdir()
    (r / "model/a.sysml").write_text("a\n")
    run(r, "git", "add", "-A")
    run(r, "git", "commit", "-q", "-m", "base")
    run(r, "git", "config", "user.signingkey", str(key))
    run(r, "git", "tag", "-s", "-m", "approve", "approval/G/qa.1")
    return core.Workspace(r), r


def test_approval_survives_merge_commit(repo):
    ws, r = repo
    run(r, "git", "switch", "-q", "-c", "feature")
    (r / "other.txt").write_text("x\n")
    run(r, "git", "add", "-A")
    run(r, "git", "commit", "-q", "-m", "feature work")
    run(r, "git", "switch", "-q", "main")
    (r / "docs.txt").write_text("y\n")
    run(r, "git", "add", "-A")
    run(r, "git", "commit", "-q", "-m", "main work")
    run(r, "git", "merge", "-q", "--no-ff", "-m", "merge", "feature")
    assert approvals.gate_status("G", ws)["open"]


def test_scope_change_in_merged_branch_closes_gate(repo):
    ws, r = repo
    run(r, "git", "switch", "-q", "-c", "feature")
    (r / "model/a.sysml").write_text("changed\n")
    run(r, "git", "commit", "-q", "-am", "edit model")
    run(r, "git", "switch", "-q", "main")
    run(r, "git", "merge", "-q", "--no-ff", "-m", "merge", "feature")
    assert not approvals.gate_status("G", ws)["open"]


def test_trust_anchor_comes_from_base_not_head(repo, monkeypatch):
    ws, r = repo
    base = run(r, "git", "rev-parse", "HEAD")
    (r / "approvals/roles.json").write_text(json.dumps({"alice": ["qa"], "mallory": ["qa"]}))
    (r / "approvals/gates.json").write_text(json.dumps({"gates": {"G": {"scope": ["model/"], "roles": []}}}))
    (r / "approvals/keys/alice.pub").unlink()
    run(r, "git", "add", "-A")
    run(r, "git", "commit", "-q", "-m", "tamper trust anchor")
    assert approvals.gates(ws)["G"]["roles"] == []
    monkeypatch.setenv("SPECFLOW_TRUST_REF", base)
    assert approvals.gates(ws)["G"]["roles"] == ["qa"]
    status = approvals.gate_status("G", ws)
    assert status["roles"]["qa"]["valid"] and status["roles"]["qa"]["signer"] == "alice"


def test_plan_maps_target_to_jobs():
    assert ci.jobs_for("main") == ["verify", "gates"]
    assert ci.jobs_for("dl/feature") == ["verify"]


def test_gate_steps_run_g4_with_scenarios_and_all_gates():
    names = [n for n, _ in ci.gate_steps()]
    assert names == ["G1", "G2", "G3", "G4"]
    assert "--run" in dict(ci.gate_steps())["G4"] and "--run" not in dict(ci.gate_steps())["G1"]


def test_run_steps_reports_every_failure(capsys):
    steps = [("a", [sys.executable, "-c", "raise SystemExit(1)"]), ("b", [sys.executable, "-c", "pass"]),
             ("c", [sys.executable, "-c", "raise SystemExit(2)"])]
    assert ci.run_steps(steps, dict(os.environ)) == 1
    out = capsys.readouterr().out
    assert "FAIL a" in out and "ok   b" in out and "failed: a, c" in out


def test_missing_base_is_an_error(repo):
    with pytest.raises(SystemExit):
        ci.resolve_base("no-such-rev-xyz")
