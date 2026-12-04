# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of 14_ci_merge_gate.feature."""
import contextlib
import io
import os
import re
import shutil
import sys

from behave import given, then, when

import ci
import gate as gatelib
from world import CODE_ROOT

TRUST_REF = "SPECFLOW_TRUST_REF"


def commit_all(world, message):
    world.git("add", "-A")
    world.git("commit", "-q", "-m", message)


def captured(call, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = call(*args)
    return result, out.getvalue()


@given('a change under review removes all required roles from gate "{gate}"')
def change_removes_roles(context, gate):
    context.base = context.world.git("rev-parse", "HEAD").stdout.strip()
    context.world.set_gate(gate, roles=[])
    commit_all(context.world, "weaken gate definition")


@given('a change under review registers the unregistered key "{signer}" with all roles')
def change_registers_key(context, signer):
    w = context.world
    context.base = w.git("rev-parse", "HEAD").stdout.strip()
    shutil.copy(w.keys.public(signer), w.root / f"approvals/keys/{signer}.pub")
    roles = w.read_json("approvals/roles.json")
    roles[signer] = w.roles_of("G1")
    w.write_json("approvals/roles.json", roles)
    commit_all(w, f"register {signer}")


@given('"{signer}" approved gate "{gate}" as every required role')
def signer_approves_all(context, signer, gate):
    for role in context.world.roles_of(gate):
        context.world.approve(gate, role, signer)


@when('I evaluate gate "{gate}" with the trust anchor of {source}')
def evaluate_with_anchor(context, gate, source):
    ref = {"the base revision": context.base, "the change under review": ""}[source]
    saved = os.environ.get(TRUST_REF)
    if ref:
        os.environ[TRUST_REF] = ref
    else:
        os.environ.pop(TRUST_REF, None)
    try:
        context.gate = gate
        context.report = gatelib.evaluate(gate, context.world.ws)
    finally:
        if saved is None:
            os.environ.pop(TRUST_REF, None)
        else:
            os.environ[TRUST_REF] = saved


@when('the CI evaluates the gates against the base revision "{revision}"')
def ci_unknown_base(context, revision):
    context.revision = revision
    try:
        ci.main(["gates", "--base", revision])
        context.stop = None
    except SystemExit as e:
        context.stop = str(e.code)


@then("the CI stops with an error naming the revision")
def ci_stops(context):
    assert context.stop and context.revision in context.stop, context.stop


@given("a feature branch and the main line each advance, the branch changing {content}")
def branches_advance(context, content):
    w = context.world
    w.git("switch", "-q", "-c", "feature")
    if content.startswith("only files outside"):
        (w.root / "notes.txt").write_text("outside the scope\n", encoding="utf-8")
        commit_all(w, "outside change")
    else:
        w.edit_element("N-001", "changed on the branch")
        w.commit("edit element on the branch")
    w.git("switch", "-q", "main")
    w.commit("main line advances")


@when("the branch is joined to the main line by a merge commit")
def join_by_merge(context):
    w = context.world
    w.git("merge", "-q", "--no-ff", "-m", "merge feature", "feature")
    assert len(w.git("rev-list", "--parents", "-n", "1", "HEAD").stdout.split()) == 3


@when('the CI plans the jobs for a change into "{target}"')
def ci_plans(context, target):
    _, out = captured(ci.main, ["plan", "--target", target])
    context.planned = out.split()


@then('the planned jobs are "{jobs}"')
def planned_jobs(context, jobs):
    assert context.planned == jobs.split(), context.planned


@when("the CI steps are listed")
def ci_steps_listed(context):
    context.verify_steps = dict(ci.verify_steps())
    context.gate_steps = dict(ci.gate_steps())


@then('the verify steps are "{names}"')
def verify_names(context, names):
    assert list(context.verify_steps) == names.split(), list(context.verify_steps)


@then("the scenario step starts a fresh run instead of reading the stored result")
def fresh_run(context):
    cmd = context.verify_steps["scenarios"]
    assert cmd[-1] == "run" and "last_run" not in " ".join(cmd), cmd


@then('the CI gate steps are "{names}"')
def gate_names(context, names):
    assert list(context.gate_steps) == names.split(), list(context.gate_steps)


@then('only the step of "{gate}" includes a spec run')
def only_gate_runs(context, gate):
    assert [g for g, cmd in context.gate_steps.items() if "--run" in cmd] == [gate]


@given('CI steps where "{a}" fails, "{b}" passes and "{c}" fails')
def failing_steps(context, a, b, c):
    def step(name, code):
        return name, [sys.executable, "-c", f"raise SystemExit({code})"]
    context.steps = [step(a, 1), step(b, 0), step(c, 2)]


@when("the CI runs the steps")
def ci_runs_steps(context):
    context.rc, context.out = captured(ci.run_steps, context.steps, dict(os.environ))


@then("the CI run fails")
def ci_run_fails(context):
    assert context.rc == 1


@then('the report lists "{failed}" as failed and "{passed}" as passed')
def ci_report(context, failed, passed):
    assert f"failed: {failed}" in context.out and f"ok   {passed}" in context.out, context.out


@given("the hosted pipeline definition")
def pipeline(context):
    context.pipeline = (CODE_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")


@then("it is triggered by pull requests only and never by a trigger with write access to the repository")
def pull_request_only(context):
    block = re.search(r"^on:\n(.*?)^\S", context.pipeline, re.MULTILINE | re.DOTALL).group(1)
    assert re.findall(r"^  (\w+):", block, re.MULTILINE) == ["pull_request"]
    assert "pull_request_target" not in context.pipeline


@then("it grants read-only repository permissions and uses no secrets")
def read_only(context):
    assert re.search(r"^permissions:\n  contents: read\n", context.pipeline, re.MULTILINE)
    assert "write" not in context.pipeline and "secrets." not in context.pipeline


@then("every action it uses is pinned to a commit")
def pinned(context):
    refs = re.findall(r"uses: \S+@(\S+)", context.pipeline)
    assert refs and all(re.fullmatch(r"[0-9a-f]{40}", r) for r in refs), refs


@then("every command it runs is the CI entry point or a dependency installation")
def only_entry_point(context):
    commands = re.findall(r"^\s*(?:- )?run: (.+)$", context.pipeline, re.MULTILINE)
    assert commands and all(c.startswith(("uv run python tools/ci.py ", "uv sync", "npm ci")) for c in commands), commands


@given("the CI documentation")
def ci_documentation(context):
    context.ci_doc = (CODE_ROOT / "docs/ci.md").read_text(encoding="utf-8")


@then('it requires the merge method "{method}" only')
def doc_merge_method(context, method):
    assert f"merge method *{method}* only" in context.ci_doc


@then('it names the required checks "{a}" and "{b}"')
def doc_checks(context, a, b):
    assert f"`{a}` and `{b}`" in context.ci_doc


@then('it names the protected tags "{a}" and "{b}"')
def doc_tags(context, a, b):
    assert f"`{a}` and `{b}`" in context.ci_doc


@then("it names the trust anchor files read from the base revision")
def doc_anchor(context):
    assert all(f in context.ci_doc for f in ("approvals/keys/", "approvals/roles.json", "approvals/gates.json"))
