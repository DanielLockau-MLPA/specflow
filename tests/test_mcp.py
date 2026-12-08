# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from mcp import Client, types

import mcp_model
import specflow_core as core


def sh(cwd, *a):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    sh(tmp_path, "git", "init", "-q", "-b", "proposal/test")
    sh(tmp_path, "git", "config", "user.email", "t@example.com")
    sh(tmp_path, "git", "config", "user.name", "t")
    (tmp_path / "model").mkdir()
    (tmp_path / "model/a.sysml").write_text("x")
    (tmp_path / "inputs.txt").write_text("hello")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-q", "-m", "init")
    monkeypatch.setattr(core, "ROOT", tmp_path.resolve())
    return tmp_path


def make_key(directory, name):
    key = directory / name
    sh(directory, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
    return key


def sign_tag(repo, tag, key):
    sh(repo, "git", "-c", "gpg.format=ssh", "-c", f"user.signingkey={key}", "tag", "-s", tag, "-m", "approved")


@pytest.fixture
def approver(repo, tmp_path_factory):
    keys = tmp_path_factory.mktemp("keys")
    key = make_key(keys, "approver")
    (repo / "approvals/keys").mkdir(parents=True)
    (repo / "approvals/keys/approver.pub").write_text((keys / "approver.pub").read_text())
    roles = ["reviewer", "owner"]
    (repo / "approvals/gates.json").write_text(json.dumps({"allow_single_person": True, "gates": {
        "G1": {"scope": ["inputs.txt"], "roles": roles}, "G2": {"scope": ["model/"], "roles": roles},
        "G3": {"scope": ["specs/"], "roles": roles}}}))
    (repo / "approvals/roles.json").write_text(json.dumps({"approver": roles}))
    return key


def approve_gate(repo, gate, key, roles=("reviewer", "owner")):
    for r in roles:
        sign_tag(repo, f"approval/{gate}/{r}", key)


def call(name, args, answer="accept", approve=True):
    async def cb(ctx, params):
        return types.ElicitResult(action=answer, content={"approve": approve} if answer == "accept" else None)

    async def run():
        async with Client(mcp_model.mcp, elicitation_callback=cb, mode="legacy") as c:
            r = await c.call_tool(name, args)
            return r.is_error, "".join(x.text for x in r.content)
    return asyncio.run(run())


def test_path_guard(repo):
    for p in ("../etc/passwd", ".git/config", "/etc/passwd"):
        err, text = call("read_document", {"path": p})
        assert err and ("outside workspace" in text or "protected" in text), p
    err, text = call("read_document", {"path": "inputs.txt"})
    assert not err and "untrusted" in text.lower()


def test_symlink_escape_rejected(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("out") / "s.txt"
    outside.write_text("secret")
    (repo / "link.txt").symlink_to(outside)
    err, _ = call("read_document", {"path": "link.txt"})
    assert err


def test_propose_edit_needs_confirmation_and_proposal_branch(repo):
    args = {"path": "model/b.sysml", "content": "y", "branch": "proposal/x", "message": "m"}
    assert call("propose_edit", args, answer="decline")[0]
    assert call("propose_edit", args, approve=False)[0]
    assert call("propose_edit", {**args, "branch": "main"})[0]
    err, text = call("propose_edit", args)
    assert not err, text
    log = subprocess.run(["git", "log", "-1", "--format=%B", "proposal/x"], cwd=repo, capture_output=True, text=True, check=True).stdout
    assert "AI-Authored-By:" in log and "Status: DRAFT" in log
    assert not (repo / "model/b.sysml").exists()


def test_propose_edit_refuses_baseline_files(repo, approver):
    approve_gate(repo, "G2", approver)
    err, text = call("propose_edit", {"path": "model/a.sysml", "content": "z", "branch": "proposal/y", "message": "m"})
    assert err and "baseline" in text


def test_unlocked_branch_allows_baseline_files_with_trailer(repo, approver, monkeypatch):
    approve_gate(repo, "G2", approver)
    args = {"path": "model/a.sysml", "content": "z", "message": "m"}
    monkeypatch.setenv("SPECFLOW_UNLOCK_BRANCHES", "proposal/open*")
    assert call("propose_edit", {**args, "branch": "proposal/other"})[0]
    assert call("propose_edit", {**args, "branch": "main"})[0]
    err, text = call("propose_edit", {**args, "branch": "proposal/open-1"})
    assert not err, text
    log = subprocess.run(["git", "log", "-1", "--format=%B", "proposal/open-1"], cwd=repo, capture_output=True, text=True, check=True).stdout
    assert "Unlocked-Baseline: model/a.sysml" in log
    err, _ = call("propose_edit", {"path": "approvals/gates.json", "content": "{}", "branch": "proposal/open-1", "message": "m"})
    assert err


def test_decision_log_validates_ids_and_appends(repo):
    shutil.copytree(core.CODE_ROOT / "model", repo / "model", dirs_exist_ok=True)
    base = {"stage": "model", "kind": "qa", "participants": ["h"], "question": "q", "decision": "d", "rationale": "r"}
    assert call("record_decision", {**base, "affected": ["SR-999"]})[0]
    assert not call("record_decision", {**base, "affected": ["SR-001"]})[0]
    assert not call("record_decision", {**base, "affected": ["SR-002"]})[0]
    text = (repo / "decisions/model.md").read_text()
    assert "DL-001" in text and "DL-002" in text


def test_model_draft_requires_baseline_and_qa(repo, approver):
    err, text = call("request_model_draft", {})
    assert err and "gate G1 is not open" in text
    approve_gate(repo, "G1", approver)
    err, text = call("request_model_draft", {})
    assert err and "Q&A" in text


def test_prompts_forbid_approval_and_require_logging():
    async def run():
        async with Client(mcp_model.mcp, mode="legacy") as c:
            names = {p.name for p in (await c.list_prompts()).prompts}
            text = (await c.get_prompt("model-qa")).messages[0].content.text
            return names, text
    names, text = asyncio.run(run())
    assert {"model-qa", "spec-qa", "review"} <= names
    assert "Ask questions first" in text and "record_decision" in text and "Never claim" in text


def test_gate_needs_all_roles_signed_by_authorised_keys(repo, approver, tmp_path_factory):
    import approvals
    sign_tag(repo, "approval/G2/reviewer", approver)
    st = approvals.gate_status("G2")
    assert not st["open"] and "owner" in st["problems"][0]
    sh(repo, "git", "tag", "-a", "approval/G2/owner", "-m", "unsigned")
    assert not approvals.gate_status("G2")["open"]
    sh(repo, "git", "tag", "-d", "approval/G2/owner")
    stranger = make_key(tmp_path_factory.mktemp("s"), "stranger")
    sign_tag(repo, "approval/G2/owner", stranger)
    assert not approvals.gate_status("G2")["open"]
    sh(repo, "git", "tag", "-d", "approval/G2/owner")
    sign_tag(repo, "approval/G2/owner", approver)
    st = approvals.gate_status("G2")
    assert st["open"] and st["single_person"]


def test_single_person_requires_explicit_allowance(repo, approver):
    import approvals
    approve_gate(repo, "G2", approver)
    assert approvals.gate_status("G2")["open"]
    cfg = json.loads((repo / "approvals/gates.json").read_text())
    cfg["allow_single_person"] = False
    (repo / "approvals/gates.json").write_text(json.dumps(cfg))
    st = approvals.gate_status("G2")
    assert not st["open"] and "separation of duties" in st["problems"][0]


def test_signer_must_hold_the_role(repo, approver):
    import approvals
    (repo / "approvals/roles.json").write_text(json.dumps({"approver": ["reviewer"]}))
    approve_gate(repo, "G2", approver)
    st = approvals.gate_status("G2")
    assert not st["open"] and "does not hold role owner" in st["roles"]["owner"]["reason"]


def test_changed_scope_invalidates_approvals(repo, approver):
    import approvals
    approve_gate(repo, "G2", approver)
    (repo / "inputs.txt").write_text("changed")
    assert approvals.gate_status("G2")["open"]
    (repo / "model/a.sysml").write_text("changed")
    sh(repo, "git", "commit", "-qam", "change")
    st = approvals.gate_status("G2")
    assert not st["open"] and "scope changed" in " ".join(st["problems"])


def test_roles_must_agree_on_content(repo, approver):
    import approvals
    sign_tag(repo, "approval/G2/reviewer", approver)
    (repo / "model/a.sysml").write_text("changed")
    sh(repo, "git", "commit", "-qam", "change")
    sign_tag(repo, "approval/G2/owner", approver)
    st = approvals.gate_status("G2")
    assert not st["open"] and "different scope content" in " ".join(st["problems"])


def test_create_approval_refuses_uncommitted_scope(repo, approver):
    import approvals
    (repo / "model/a.sysml").write_text("changed")
    with pytest.raises(core.Rejected):
        approvals.create_approval("G2", "reviewer", "m")


def test_approver_keys_are_protected_from_agent(repo):
    err, text = call("read_document", {"path": "approvals/keys/x.pub"})
    assert err and "protected" in text
    err, text = call("propose_edit", {"path": "approvals/keys/evil.pub", "content": "k", "branch": "proposal/k", "message": "m"})
    assert err and "protected" in text


def test_baseline_outside_gate_scope_stays_editable(repo, approver):
    approve_gate(repo, "G2", approver)
    err, text = call("propose_edit", {"path": "inputs.txt", "content": "n", "branch": "proposal/z", "message": "m"})
    assert not err, text


def test_decision_log_is_append_only_through_proposals(repo):
    shutil.copytree(core.CODE_ROOT / "model", repo / "model", dirs_exist_ok=True)
    base = {"stage": "model", "kind": "qa", "participants": ["h"], "question": "q", "decision": "d", "rationale": "r",
            "affected": ["SR-001"]}
    assert not call("record_decision", base)[0]
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-qm", "log")
    old = (repo / "decisions/model.md").read_text()
    edit = {"path": "decisions/model.md", "branch": "proposal/log", "message": "m"}
    assert call("propose_edit", {**edit, "content": old.replace("DL-001", "DL-009")})[0]
    assert call("propose_edit", {**edit, "content": ""})[0]
    assert not call("propose_edit", {**edit, "content": old + "\n## DL-002\n"})[0]


def test_new_revision_supersedes_old_and_keeps_history(repo, approver):
    import approvals
    approve_gate(repo, "G2", approver)
    (repo / "model/a.sysml").write_text("changed")
    sh(repo, "git", "commit", "-qam", "change")
    assert not approvals.gate_status("G2")["open"]
    sh(repo, "git", "config", "user.signingkey", str(approver))
    for role in ("reviewer", "owner"):
        approvals.create_approval("G2", role, "re-approve")
    st = approvals.gate_status("G2")
    assert st["open"] and st["roles"]["owner"]["revision"] == 1
    assert [r for r, _ in approvals.role_tags(core.Workspace(), "G2", "owner")] == [0, 1]


def test_decision_log_idempotent_supersede_and_open(repo, monkeypatch):
    (repo / "decisions").mkdir()
    monkeypatch.setattr(core, "model_ids", lambda ws=None: {"SR-001"})
    args = ("model", "qa", ["a"], "q?", "d", "r", ["SR-001"])
    first = core.record_decision(*args)
    assert core.record_decision(*args) == first
    assert core.find_decision(core.decision_key(*args))["id"] == first
    opened = core.record_decision("model", "qa", ["a"], "q2?", "tbd", "r", ["SR-001"], status="open")
    assert f"## {opened}" in core.list_decisions("model", only="open")
    closed = core.record_decision("model", "qa", ["a"], "q2?", "yes", "r", ["SR-001"], supersedes=[opened])
    assert f"## {opened}" not in core.list_decisions("model", only="open")
    current = core.list_decisions("model", only="current")
    assert f"## {closed}" in current and f"## {opened}" not in current
    assert len({first, opened, closed}) == 3


def test_propose_patch_multi_file_atomic_and_validated(repo, monkeypatch):
    (repo / "notes.txt").write_text("alpha beta alpha")
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", "notes")
    seen = {}

    def fake_validate(root, stage="all", before=None):
        seen["root"] = root
        return {"model": {"ok": True, "errors": [], "warnings": 0}, "trace": {"ok": True, "violations": 0, "first": []}}
    monkeypatch.setattr(core, "validate_tree", fake_validate)
    edits = [{"path": "notes.txt", "search": "beta", "replace": "gamma"},
             {"path": "inputs.txt", "search": "hello", "replace": "bye"}]
    err, text = call("propose_patch", {"edits": edits, "branch": "proposal/p", "message": "m"})
    assert not err and '"ok": true' in text.lower().replace("True", "true")
    assert core.git("show", "proposal/p:notes.txt", cwd=repo) == "alpha gamma alpha"
    assert core.git("show", "proposal/p:inputs.txt", cwd=repo) == "bye"
    assert (repo / "inputs.txt").read_text() == "hello"
    # ambiguous search text: nothing is committed, even for the valid edit
    head = core.git("rev-parse", "proposal/p", cwd=repo)
    bad = [edits[1], {"path": "notes.txt", "search": "alpha", "replace": "x"}]
    assert call("propose_patch", {"edits": bad, "branch": "proposal/p", "message": "m"})[0]
    assert core.git("rev-parse", "proposal/p", cwd=repo) == head
    assert call("propose_patch", {"edits": edits, "branch": "main", "message": "m"})[0]


def test_propose_patch_aborts_on_model_errors(repo, monkeypatch):
    monkeypatch.setattr(core, "validate_tree", lambda root, stage="all", before=None: {"model": {"ok": False, "errors": ["boom"], "warnings": 0},
                                                             "trace": {"ok": True, "violations": 0, "first": []}})
    err, text = call("propose_patch", {"edits": [{"path": "inputs.txt", "search": "hello", "replace": "x"}],
                                       "branch": "proposal/q", "message": "m"})
    assert err and "does not validate" in text
    assert not core.git("branch", "--list", "proposal/q", cwd=repo)


def test_gate_reports_uncommitted_scope_changes(repo, approver):
    import gate
    approve_gate(repo, "G2", approver)
    assert gate.evaluate("G2", core.Workspace())["uncommitted"] == []
    (repo / "model/a.sysml").write_text("edited directly")
    rep = gate.evaluate("G2", core.Workspace())
    assert rep["uncommitted"] == ["model/a.sysml"] and not rep["open"]
    assert any("uncommitted" in p for p in rep["problems"])


def test_edit_element_is_confined_to_one_element(repo, monkeypatch):
    src = ("package P {\n"
           "  requirement <'SR-001'> A { doc /* keep { brace */ attribute x = 'same'; }\n"
           "  requirement <'SR-002'> B { doc /* same text */ }\n}\n")
    (repo / "model/a.sysml").write_text(src)
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-q", "-m", "m")
    monkeypatch.setattr(core, "validate_tree", lambda root, stage="all", before=None: {"model": {"ok": True, "errors": [], "warnings": 0},
                                                             "trace": {"ok": True, "violations": 0, "first": []}})
    args = {"element_id": "SR-002", "search": "same text", "replace": "new text", "branch": "proposal/e", "message": "m"}
    err, _ = call("edit_element", args)
    assert not err
    new = core.git("show", "proposal/e:model/a.sysml", cwd=repo)
    assert "new text" in new and "'same'" in new and "keep { brace" in new
    assert call("edit_element", {**args, "search": "nothing here"})[0]
    assert call("edit_element", {**args, "element_id": "SR-009"})[0]


def _model_branch(repo, branch, element):
    core.propose_edit("model/b.sysml", f"package B {{ requirement <'{element}'> Z {{ doc /* z */ }} }}\n", branch, "add")


def test_decision_on_a_proposal_branch_cites_branch_only_elements(repo):
    _model_branch(repo, "proposal/d", "SR-009")
    with pytest.raises(core.Rejected, match="unknown element ID: SR-009"):
        core.record_decision("model", "review", ["a"], "q", "d", "r", ["SR-009"])
    eid = core.record_decision("model", "review", ["a"], "q", "d", "r", ["SR-009"], branch="proposal/d", request_key="k1")
    assert eid == "DL-001" and not (repo / "decisions").exists()
    assert "affected: SR-009" in core.git("show", "proposal/d:decisions/model.md", cwd=repo)
    assert core.record_decision("model", "review", ["a"], "q", "d", "r", ["SR-009"], branch="proposal/d", request_key="k1") == eid
    assert core.git("rev-list", "--count", "HEAD..proposal/d", cwd=repo) == "2"
    with pytest.raises(core.Rejected, match="does not exist"):
        core.record_decision("model", "review", ["a"], "q", "d", "r", [], branch="proposal/none")


def test_decision_ids_do_not_collide_between_branch_and_working_tree(repo):
    _model_branch(repo, "proposal/n", "SR-009")
    core.record_decision("model", "qa", ["a"], "q1", "d", "r", [])
    assert core.record_decision("model", "qa", ["a"], "q2", "d", "r", [], branch="proposal/n") == "DL-002"


def test_dangling_decision_reference_is_a_refs_violation(repo, monkeypatch):
    import tracecheck
    (repo / "decisions").mkdir()
    (repo / "decisions/model.md").write_text("# Decision log: model\n\n## DL-001\n- affected: SR-777\n")
    monkeypatch.setattr(tracecheck, "read_model", dict)
    monkeypatch.setattr(tracecheck, "ids_and_names", lambda m: ({}, {}))
    monkeypatch.setattr(tracecheck, "link_statements", lambda s: [])
    import approvals
    monkeypatch.setattr(approvals, "gates", lambda ws: [])
    found = tracecheck.reference_findings(core.Workspace())
    assert [(v["rule"], v["element"]) for v in found] == [("decision-affected-dangling", "DL-001:SR-777")]


def test_list_proposals_and_read_diff(repo):
    _model_branch(repo, "proposal/l", "SR-008")
    info = {p["branch"]: p for p in core.list_proposals()}["proposal/l"]
    assert info["files"] == ["model/b.sysml"] and info["commits"] == 1 and not info["merged"]
    diff = core.read_proposal_diff("proposal/l")
    assert "+package B" in diff and "SR-008" in diff
    assert "+package B" in core.read_proposal_diff("proposal/l", "model/b.sysml")
    assert core.read_proposal_diff("proposal/l", "model/a.sysml") == ""
    with pytest.raises(core.Rejected):
        core.read_proposal_diff("main")
    sh(repo, "git", "merge", "-q", "proposal/l")
    assert {p["branch"]: p for p in core.list_proposals()}["proposal/l"]["merged"]


def test_default_stage_follows_the_changed_files():
    assert core.default_stage(["specs/features/a.feature", "model/00_needs.sysml"]) == "spec"
    assert core.default_stage(["model/00_needs.sysml", "model/05_sources.sysml"]) == "needs"
    assert core.default_stage(["model/30_design_requirements.sysml", "decisions/model.md"]) == "model"


def test_trace_report_separates_introduced_from_preexisting(tmp_path, monkeypatch):
    def v(rule, element):
        return {"stage": "model", "rule": rule, "element": element, "message": "m"}
    old = [v("a", "DR-1"), v("b", "DR-2")]
    monkeypatch.setattr(core, "trace_violations", lambda root, stage="all": ([v("a", "DR-1"), v("c", "DR-3")], ""))
    trace = core.validate_tree(tmp_path, "model", old)["trace"]
    assert trace["stage"] == "model" and not trace["ok"] and trace["violations"] == 2
    assert [x["element"] for x in trace["first"]] == ["DR-3"]
    assert (trace["introduced"], trace["preexisting"], trace["resolved"]) == (1, 1, 1)
