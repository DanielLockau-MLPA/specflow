# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 12: patch proposals, orphans, decision lookup, confirmation shell, agent setup."""
import asyncio
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

from behave import given, then, when

import arch
import confirm_oob
import install_agent_docs
import specflow_core as core
import tracecheck
from d_mcp_helpers import SERVERS, answer, call

ELEMENT_FILES = {"SR": "model/20_system_requirements.sysml", "DR": "model/30_design_requirements.sysml"}
FILES = [ELEMENT_FILES["SR"], ELEMENT_FILES["DR"]]


def doc_of(w, element):
    """(file, text) of the doc comment of an element."""
    rel = ELEMENT_FILES[element[:2]]
    text = (w.root / rel).read_text(encoding="utf-8")
    m = re.search(rf"<'{re.escape(element)}'>.*?doc\s*/\*\s*(.*?)\s*\*/", text, re.DOTALL)
    assert m, element
    return rel, m.group(1)


def set_env(context, name, value):
    old = os.environ.get(name)
    os.environ[name] = value
    context.add_cleanup(lambda: os.environ.pop(name, None) if old is None else os.environ.__setitem__(name, old))


def propose(context, edits, branch):
    context.branch = branch
    context.base = context.world.git("rev-parse", "HEAD").stdout.strip()
    context.result = context.error = None
    try:
        context.result = core.propose_patch(edits, branch, "patch", context.world.ws, session="s-1")
    except core.Rejected as e:
        context.error = e


def changing(w, element):
    rel, text = doc_of(w, element)
    return {"path": rel, "search": text, "replace": f"{text} Patched."}


def branch_files(w, branch, rel):
    return w.git("show", f"{branch}:{rel}").stdout


# --- patch proposals ---------------------------------------------------------

@when('the agent proposes a patch changing "{first}" and "{second}" on the branch "{branch}"')
def patch_two(context, first, second, branch):
    propose(context, [changing(context.world, first), changing(context.world, second)], branch)


@then('the branch "{branch}" has one new commit marked as AI-authored draft')
def one_draft_commit(context, branch):
    w = context.world
    assert context.error is None, context.error
    assert w.git("rev-list", "--count", f"{context.base}..{branch}").stdout.strip() == "1"
    message = w.git("log", "-1", "--format=%B", branch).stdout
    assert "Status: DRAFT" in message and f"{core.AI_TRAILER}: s-1" in message, message


@then("both edited elements carry the new text on that branch")
def both_edited(context):
    for element in ("SR-004", "DR-002"):
        rel, text = doc_of(context.world, element)
        assert "Patched." not in text
        assert re.search(rf"<'{element}'>.*?Patched\.", branch_files(context.world, context.branch, rel), re.DOTALL)


@then("the checked-out branch is unchanged")
def checkout_unchanged(context):
    w = context.world
    assert w.git("rev-parse", "HEAD").stdout.strip() == context.base
    assert w.git("status", "--porcelain", "--untracked-files=all").stdout == ""


@when("the agent proposes a patch whose search text {problem} on the branch \"{branch}\"")
def patch_bad(context, problem, branch):
    rel, _text = doc_of(context.world, "SR-004")
    search = {"does not occur": "text that is nowhere in the model", "occurs more than once": "shall",
              "breaks the model syntax": "requirement <'SR-004'>"}[problem]
    replace = "requirement <'SR-004'" if problem == "breaks the model syntax" else "x"
    propose(context, [{"path": rel, "search": search, "replace": replace}], branch)


@then("the proposal is rejected")
def proposal_rejected(context):
    assert context.error is not None and context.result is None, context.result


@then('the branch "{branch}" does not exist')
def branch_absent(context, branch):
    assert context.world.git("branch", "--list", branch).stdout == ""


@when('the agent proposes a patch removing the allocation of "{element}" on the branch "{branch}"')
def patch_gap(context, element, branch):
    names = arch.ids_and_names(arch.read_model(context.world.root))[0]
    name = {i: n for n, i in names.items()}[element]
    text = (context.world.root / "model/40_architecture.sysml").read_text(encoding="utf-8")
    line = re.search(rf"^[ \t]*satisfy {name} by [\w.]+;\n", text, re.MULTILINE).group(0)
    propose(context, [{"path": "model/40_architecture.sysml", "search": line, "replace": ""}], branch)


@then("the proposal is committed with a validation report")
def committed_with_report(context):
    assert context.error is None, context.error
    commit, report = context.result
    assert re.fullmatch(r"[0-9a-f]{40}", commit) and report["model"]["ok"], report


@then('the validation report lists the trace violation of "{element}"')
def report_lists_violation(context, element):
    trace = context.result[1]["trace"]
    assert not trace["ok"] and element in json.dumps(trace["first"]), trace


@given('the operator {unlock} the branch "{branch}"')
def operator_unlocks(context, unlock, branch):
    if unlock == "has unlocked":
        set_env(context, "SPECFLOW_UNLOCK_BRANCHES", branch)
    else:
        os.environ.pop("SPECFLOW_UNLOCK_BRANCHES", None)


@then("the proposal is committed with the unlocked baseline files marked")
def committed_unlocked(context):
    assert context.error is None, context.error
    message = context.world.git("log", "-1", "--format=%B", context.branch).stdout
    for rel in FILES:
        assert f"Unlocked-Baseline: {rel}" in message, message


@when('the agent edits "{element}" replacing text that occurs in "{source}" on the branch "{branch}"')
def edit_element(context, element, source, branch):
    w = context.world
    _rel, text = doc_of(w, source)
    context.branch = branch
    context.error = context.result = None
    try:
        context.result = core.propose_element_edit(element, text, f"{text} Edited.", branch, "edit", w.ws, session="s-1")
    except core.Rejected as e:
        context.error = e


@then('only "{element}" differs on the branch "{branch}"')
def only_element_differs(context, element, branch):
    w = context.world
    changed = w.git("diff", "--name-only", f"HEAD..{branch}").stdout.split()
    assert changed == [ELEMENT_FILES[element[:2]]], changed
    diff = w.git("diff", "-U0", f"HEAD..{branch}").stdout
    assert "Edited." in diff and diff.count("\n+") == 2, diff


# --- orphans and decision lookup ---------------------------------------------

@when("I list the orphans of the model")
def list_orphans(context):
    context.lib = tracecheck.load_model()
    context.cli = subprocess.run([sys.executable, str(core.CODE_ROOT / "tools/arch.py"), "orphans"], cwd=context.world.root,
                                 capture_output=True, text=True, check=False)
    context.tool = call(SERVERS["model"], "orphans", {})


@then("the orphans are reported by the library, by the model server and by the command line")
def orphans_reported(context):
    id_info, links, allocated = context.lib
    expected = arch.orphans(id_info, links, allocated)
    assert expected, "the project model is expected to contain elements without trace links"
    err, text = context.tool
    assert not err and sorted(re.findall(r'"id":\s*"([^"]+)"', text)) == expected, text
    assert all(f"ORPHAN {i} " in context.cli.stdout for i in expected), context.cli.stdout


@then("the orphan report does not fail the build")
def orphans_exit_zero(context):
    assert context.cli.returncode == 0


@when('the agent records a decision with the request key "{key}" and the human approves')
def record_with_key(context, key):
    args = {"stage": "model", "kind": "qa", "participants": ["alice"], "question": "scope?", "decision": "in scope",
            "rationale": "agreed", "affected": ["SR-004"], "request_key": key}
    context.rejected, context.out = call(SERVERS["model"], "record_decision", args, answer(approve=True))
    assert not context.rejected and re.fullmatch(r"DL-\d+", context.out.strip()), context.out
    context.dl = context.out.strip()


@then('fetching the decision by "{key}" returns the recorded entry')
def fetch_known(context, key):
    err, text = call(SERVERS["model"], "get_decision", {"request_key": key})
    assert not err and f"## {context.dl}" in text and "in scope" in text, text


@then('fetching the decision by "{key}" returns "not found"')
def fetch_unknown(context, key):
    assert call(SERVERS["model"], "get_decision", {"request_key": key}) == (False, "not found")


@when('the agent records the open question "{opened}" and a decision "{closed}" superseding it')
def record_superseding(context, opened, closed):
    base = {"stage": "model", "kind": "qa", "participants": ["alice"], "question": "scope?", "rationale": "agreed",
            "affected": ["SR-004"]}
    results = []
    for args in ({**base, "decision": "to be decided", "status": "open", "request_key": opened},
                 {**base, "decision": "in scope", "request_key": closed, "supersedes": None}):
        if args["request_key"] == closed:
            args["supersedes"] = [results[0]]
        err, text = call(SERVERS["model"], "record_decision", args, answer(approve=True))
        assert not err and re.fullmatch(r"DL-\d+", text.strip()), text
        results.append(text.strip())
    context.question, context.decision_id = results


def listed(only):
    err, text = call(SERVERS["model"], "list_decisions", {"stage": "model", "only": only})
    assert not err, text
    return text


@then("the open items of the model log no longer list the question")
def open_items_without_question(context):
    assert f"## {context.question}" not in listed("open")


@then("the current entries of the model log list the decision but not the question")
def current_entries(context):
    text = listed("current")
    assert f"## {context.decision_id}" in text and f"## {context.question}" not in text


# --- signed human decisions --------------------------------------------------

class NoElicit:
    async def elicit(self, *a, **k):
        raise RuntimeError("client cannot elicit")


async def wait_pending(ws):
    for _ in range(100):
        files = list(confirm_oob.pending_dir(ws).glob("*.json"))
        if files:
            return files[0].stem
        await asyncio.sleep(0.05)
    raise AssertionError("no pending request")


@given("a request is pending")
def request_pending(context):
    context.message = "Commit x"
    confirm_oob.create_request(context.world.ws, context.message, 60)


@given("a request waits for the human decision")
def request_waits(context):
    context.message = "Commit x"


@when('the human signs "{decision}" with {key}')
def human_signs(context, decision, key):
    w = context.world
    private = w.keys.private("alice" if key == "a key holding a role" else "mallory")

    async def flow():
        task = asyncio.create_task(confirm_oob.confirm(None, context.message, 1.5, w.ws))
        request_id = await wait_pending(w.ws)
        confirm_oob.sign_decision(w.ws, request_id, decision, private)
        context.request_id = request_id
        context.sig = (confirm_oob.pending_dir(w.ws) / f"{request_id}.{decision}.sig").read_text(encoding="utf-8")
        context.decision = decision
        context.signer = confirm_oob.verify(w.ws, request_id, context.message, decision, context.sig)
        try:
            await task
            return None
        except core.Rejected as e:
            return e

    context.error = asyncio.run(flow())


@then("the request is {outcome}")
def request_outcome(context, outcome):
    if outcome == "approved":
        assert context.error is None and context.signer == "alice"
        assert not list(confirm_oob.pending_dir(context.world.ws).glob("*"))
    elif outcome == "declined":
        assert isinstance(context.error, core.Rejected) and "declined" in str(context.error)
    else:
        assert outcome == "not answered by a human"
        assert context.signer is None and "no signed human answer" in str(context.error), context.error


@then("the signature is valid only for that request, message and decision")
def signature_bound(context):
    ws, rid, sig = context.world.ws, context.request_id, context.sig
    assert confirm_oob.verify(ws, rid, context.message, context.decision, sig) == "alice"
    assert confirm_oob.verify(ws, rid, "Commit y", context.decision, sig) is None
    assert confirm_oob.verify(ws, "0" * 16, context.message, context.decision, sig) is None
    assert confirm_oob.verify(ws, rid, context.message, "deny", sig) is None


@given("a client that cannot ask the human")
def client_cannot_ask(context):
    context.client = NoElicit()


@when('a state-changing call is confirmed in the mode "{mode}"')
def confirmed_in_mode(context, mode):
    w = context.world
    os.environ.pop("SPECFLOW_CONFIRM_MODE", None)
    if mode != "default":
        set_env(context, "SPECFLOW_CONFIRM_MODE", mode)
    set_env(context, "SPECFLOW_CONFIRM_TIMEOUT", "2")
    context.add_cleanup(lambda: os.environ.pop("SPECFLOW_CONFIRM_MODE", None))

    async def flow():
        task = asyncio.create_task(core.confirm(context.client, "Commit x"))
        if mode == "auto":
            confirm_oob.sign_decision(w.ws, await wait_pending(w.ws), "approve", w.keys.private("alice"))
        try:
            await task
            return None
        except core.Rejected as e:
            return e

    context.error = asyncio.run(flow())
    context.pending = list(confirm_oob.pending_dir(w.ws).glob("*.json"))


@then("the confirmation is refused without creating a pending request")
def refused_without_request(context):
    assert context.error and "no confirmation channel" in str(context.error) and not context.pending


@then("the confirmation waits for a signed human answer and then proceeds")
def waited_and_proceeded(context):
    assert context.error is None


@then("the confirmation is refused as an invalid confirmation mode")
def refused_invalid_mode(context):
    assert context.error and "invalid SPECFLOW_CONFIRM_MODE" in str(context.error)


# --- the confirmation shell ----------------------------------------------------

@given("three requests wait for the human decision")
def three_requests(context):
    ws = context.world.ws
    context.ids = [confirm_oob.create_request(ws, f"Commit {n}", 60) for n in "abc"]
    context.shown = []


@when('the human answers the shell with "{first}", "{second}" and "{third}"')
def shell_answers(context, first, second, third):
    w = context.world
    answers = iter([first, second, third, "q"])
    confirm_oob.run_shell(w.ws, w.keys.private("alice"), ask=lambda _p: next(answers), sleep=lambda _s: None,
                          out=context.shown.append, max_polls=10)


@then("the first request is signed as approved and the third as declined")
def first_and_third_signed(context):
    ws, (first, _second, third) = context.world.ws, context.ids
    d = confirm_oob.pending_dir(ws)
    assert confirm_oob.verify(ws, first, "Commit a", "approve", (d / f"{first}.approve.sig").read_text(encoding="utf-8")) == "alice"
    assert confirm_oob.verify(ws, third, "Commit c", "deny", (d / f"{third}.deny.sig").read_text(encoding="utf-8")) == "alice"


@then("the second request is shown but stays pending")
def second_pending(context):
    ws, second = context.world.ws, context.ids[1]
    assert not list(confirm_oob.pending_dir(ws).glob(f"{second}.*.sig"))
    assert any("Commit b" in str(s) for s in context.shown)


@given("only an expired request exists")
def expired_request(context):
    confirm_oob.create_request(context.world.ws, "Commit old", -1)


@when("the shell polls three times without a human present")
def shell_polls(context):
    w = context.world
    context.asked, context.sleeps = [], []
    confirm_oob.run_shell(w.ws, w.keys.private("alice"), ask=lambda p: context.asked.append(p) or "q",
                          sleep=context.sleeps.append, out=lambda *_: None, max_polls=3)


@then("nobody is asked and no answer is signed")
def nobody_asked(context):
    assert context.asked == [] and len(context.sleeps) == 3
    assert not list(confirm_oob.pending_dir(context.world.ws).glob("*.sig"))


@when("the confirmation command is started without an interactive terminal")
def command_without_tty(context):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO("")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        context.code = confirm_oob.main(["approve", "0" * 16])
        context.listing_code = confirm_oob.main(["list"])
    context.err, context.listing = err.getvalue(), out.getvalue()


@then("the command refuses to decide")
def command_refuses(context):
    assert context.code == 1 and "interactive terminal" in context.err, context.err
    assert not list(confirm_oob.pending_dir(context.world.ws).glob("*.sig"))


@then("listing the pending requests shows the request")
def listing_shows_request(context):
    assert context.listing_code == 0 and context.message in context.listing, context.listing


# --- agent setup ---------------------------------------------------------------

@when("the agent instructions are installed for a project")
def install_instructions(context):
    context.project = Path(tempfile.mkdtemp(prefix="specflow-project-"))
    context.add_cleanup(lambda: subprocess.run(["rm", "-rf", str(context.project)], check=False))
    context.first = install_agent_docs.install(context.project)


@then("the project has AGENTS.md and the specflow skill")
def project_has_files(context):
    written, skipped = context.first
    assert {p.name for p in written} == {"AGENTS.md", "SKILL.md"} and not skipped
    assert "{{" not in (context.project / "AGENTS.md").read_text(encoding="utf-8")


@then("the skill description is quoted so that the front matter stays valid")
def skill_quoted(context):
    text = (context.project / ".github/skills/specflow/SKILL.md").read_text(encoding="utf-8")
    description = re.search(r"^description: (.*)$", text, re.MULTILINE).group(1)
    assert description.startswith('"') and description.endswith('"'), description


@then("an existing file is kept unless the installation is forced")
def kept_unless_forced(context):
    written, skipped = install_agent_docs.install(context.project)
    assert not written and len(skipped) == 2
    written, _skipped = install_agent_docs.install(context.project, force=True)
    assert len(written) == 2


@when("the installer command is run for a new project")
def installer_command(context):
    context.project = Path(tempfile.mkdtemp(prefix="specflow-project-"))
    context.add_cleanup(lambda: subprocess.run(["rm", "-rf", str(context.project)], check=False))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        context.code = install_agent_docs.main([str(context.project)])
    context.stdout = out.getvalue()


@then("it reports the written files and succeeds")
def installer_reports(context):
    assert context.code == 0 and "wrote" in context.stdout and (context.project / "AGENTS.md").exists(), context.stdout


@when("the installer command is run without a workspace")
def installer_without_workspace(context):
    err = io.StringIO()
    with mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k != "SPECFLOW_ROOT"}, clear=True), \
            contextlib.redirect_stderr(err):
        context.code = install_agent_docs.main([])
    context.stderr = err.getvalue()


@then("it refuses with a usage error")
def installer_refuses(context):
    assert context.code == 2 and "SPECFLOW_ROOT" in context.stderr


@when("the tools are started with the workspace variable set")
def notice_with_root(context):
    context.notice = core.root_notice()


@then("the notice names the workspace")
def notice_names_workspace(context):
    assert f"workspace: {core.ROOT}" in context.notice and "WARNING" not in context.notice


@when("the tools are started without the workspace variable inside another repository")
def notice_without_root(context):
    other = context.world.dir / "other"
    other.mkdir()
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    env = {k: v for k, v in os.environ.items() if k != "SPECFLOW_ROOT"}
    with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(Path, "cwd", return_value=other):
        context.notice = core.root_notice()
    context.other = other.resolve()


@then("the notice warns about the repository and names the variable to set")
def notice_warns(context):
    assert "WARNING" in context.notice and str(context.other) in context.notice and "SPECFLOW_ROOT=" in context.notice
    assert "defaulting to the tool checkout" in context.notice
