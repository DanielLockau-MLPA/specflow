# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 16: proposal review support and confirmation channel diagnostics."""
import asyncio
import json
import re

from behave import given, then, when

import confirm_oob
import specflow_core as core
import tracecheck
from d_mcp_helpers import SERVERS, call

NEW_FILE = "model/90_added.sysml"


def element_text(element):
    return f"package Added {{ requirement <'{element}'> Added {{ doc /* added */ }} }}\n"


def run_confirm(context, shell_running):
    ws = context.world.ws
    if shell_running:
        confirm_oob.beat(ws)
    context.error = None
    try:
        asyncio.run(confirm_oob.confirm(None, "Commit x", 0.3, ws))
    except core.ConfirmationTimeout as e:
        context.error = e


@when("a confirmation request expires while no confirmation terminal has been running")
def expires_without_terminal(context):
    run_confirm(context, False)


@when("a confirmation request expires while a confirmation terminal is running")
def expires_with_terminal(context):
    run_confirm(context, True)


@then("the call fails because the confirmation channel is not reachable")
def channel_unreachable(context):
    assert isinstance(context.error, core.ConfirmationChannelUnreachable), context.error
    assert "not reachable" in str(context.error)


@then("the error names the command that starts the confirmation terminal")
def error_names_command(context):
    assert confirm_oob.START_COMMAND in str(context.error), context.error


@then("the call fails because no signed human answer arrived")
def no_signed_answer(context):
    assert isinstance(context.error, core.ConfirmationTimeout), context.error
    assert "no signed human answer" in str(context.error)


@then("the error does not claim that the channel is unreachable")
def error_not_unreachable(context):
    assert not isinstance(context.error, core.ConfirmationChannelUnreachable)
    assert "not reachable" not in str(context.error)


@given('a proposal branch "{branch}" that adds the element "{element}"')
def branch_adds_element(context, branch, element):
    core.propose_edit(NEW_FILE, element_text(element), branch, "add element", context.world.ws)
    context.branch = branch
    context.element = element


def record(context, affected, branch=None):
    context.error = None
    try:
        return core.record_decision("model", "review", ["agent"], f"q {affected}", "d", "r", affected,
                                    context.world.ws, branch=branch, request_key=f"k-{branch}-{affected}")
    except core.Rejected as e:
        context.error = e


@when('the agent records a decision affecting "{element}" on the branch "{branch}"')
def decision_on_branch(context, element, branch):
    context.decision = record(context, [element], branch)
    assert context.error is None, context.error


@then("the entry is committed to that branch and not to the working tree")
def entry_on_branch(context):
    w = context.world
    wt = w.root / "decisions/model.md"
    assert not wt.exists() or f"affected: {context.element}" not in wt.read_text(encoding="utf-8")
    assert f"affected: {context.element}" in core.git("show", f"{context.branch}:decisions/model.md", cwd=w.root)


@then("repeating the request returns the same decision ID")
def repeat_same_id(context):
    assert record(context, [context.element], context.branch) == context.decision


@when('the agent records a decision affecting "{element}" without naming the branch')
def decision_without_branch(context, element):
    record(context, [element])


@then("the decision is rejected as citing an unknown element")
def rejected_unknown_element(context):
    assert isinstance(context.error, core.Rejected) and "unknown element ID" in str(context.error), context.error


@when('the agent records a decision on the branch "{branch}"')
def decision_on_branch_without_elements(context, branch):
    context.decision = record(context, [], branch)


@then("the decision is rejected because the branch does not exist")
def rejected_missing_branch(context):
    assert isinstance(context.error, core.Rejected) and "does not exist" in str(context.error), context.error


@given("the agent has recorded a decision in the working tree")
def decision_in_working_tree(context):
    context.tree_decision = record(context, [])
    assert context.error is None, context.error


@then("the new decision ID differs from the one in the working tree")
def ids_differ(context):
    assert context.decision != context.tree_decision, (context.decision, context.tree_decision)


@given('a decision log entry citing the element "{element}" that the model does not contain')
def dangling_entry(context, element):
    w = context.world
    (w.root / "decisions").mkdir(exist_ok=True)
    (w.root / "decisions/model.md").write_text(f"# Decision log: model\n\n## DL-001\n- affected: {element}\n", encoding="utf-8")


@when("the reference stage of the trace check runs")
def run_refs(context):
    context.findings = tracecheck.reference_findings(context.world.ws)


@then('the report lists the dangling decision reference "{ref}"')
def lists_dangling(context, ref):
    found = [(v["rule"], v["element"]) for v in context.findings]
    assert ("decision-affected-dangling", ref) in found, found


@when("the agent lists the proposals")
def list_them(context):
    err, text = call(SERVERS["model"], "list_proposals", {})
    assert not err, text
    decoder, pos, items = json.JSONDecoder(), 0, []
    while pos < len(text):  # one JSON object per listed proposal, concatenated
        item, pos = decoder.raw_decode(text, pos)
        items.append(item)
    context.listing = {p["branch"]: p for p in items}


@then('"{branch}" is listed as unmerged with its changed file')
def listed_unmerged(context, branch):
    info = context.listing[branch]
    assert not info["merged"] and info["files"] == [NEW_FILE], info


@when('the agent reads the diff of "{branch}"')
def read_diff(context, branch):
    err, context.diff = call(SERVERS["spec"], "read_proposal_diff", {"branch": branch})
    assert not err, context.diff


@then("the diff shows the added element")
def diff_shows_element(context):
    assert "+package Added" in context.diff and context.element in context.diff, context.diff


@then("reading the diff of a branch outside proposal/ is refused")
def diff_refused(context):
    err, _text = call(SERVERS["model"], "read_proposal_diff", {"branch": "main"})
    assert err


@given("the model has a trace gap before the proposal")
def gap_before(context):
    context.gap = context.world.make_gap()


@when('the agent proposes a wording change of "{element}" on the branch "{branch}"')
def wording_change(context, element, branch):
    w = context.world
    text = (w.root / "model/20_system_requirements.sysml").read_text(encoding="utf-8")
    m = re.search(rf"<'{re.escape(element)}'>.*?doc\s*/\*\s*(.*?)\s*\*/", text, re.DOTALL)
    context.error = context.result = None
    try:
        context.result = core.propose_patch(
            [{"path": "model/20_system_requirements.sysml", "search": m.group(1), "replace": f"{m.group(1)} Reworded."}],
            branch, "reword", w.ws, session="s-1")
    except core.Rejected as e:
        context.error = e


@then('the proposal trace report names the stage "{stage}"')
def report_stage(context, stage):
    assert context.result[1]["trace"]["stage"] == stage, context.result[1]["trace"]


@then("the report counts the existing gap as pre-existing and no violation as introduced")
def report_counts(context):
    trace = context.result[1]["trace"]
    assert trace["introduced"] == 0 and trace["preexisting"] >= 1, trace


@then("the proposal is not blocked by the gap")
def not_blocked(context):
    assert context.error is None and context.result[1]["trace"]["ok"], (context.error, context.result)


@when('the agent traces "{element}" on the branch "{branch}"')
def trace_on_branch(context, element, branch):
    context.element = element
    err, text = call(SERVERS["model"], "trace", {"element_id": element, "branch": branch})
    assert not err, text
    context.traced = json.loads(text)


@then("the trace answer names the element")
def trace_names_element(context):
    assert context.traced["id"] == context.element, context.traced


@then("the same trace without the branch rejects the element as unknown")
def trace_without_branch(context):
    err, text = call(SERVERS["model"], "trace", {"element_id": context.element})
    assert err and "unknown element ID" in text, text


@when('the agent validates the branch "{branch}"')
def validate_branch(context, branch):
    err, text = call(SERVERS["model"], "validate", {"branch": branch})
    assert not err, text
    context.validation = json.loads(text)


@then('the validation report names the trace stage "{stage}"')
def validation_stage(context, stage):
    assert context.validation["trace"]["stage"] == stage, context.validation["trace"]


@then('the validation report lists "{element}" as an introduced violation')
def validation_introduced(context, element):
    trace = context.validation["trace"]
    assert trace["introduced"] >= 1 and any(v["element"] == element for v in trace["first"]), trace
