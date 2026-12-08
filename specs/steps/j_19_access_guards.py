# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 19: ID guard on proposals, impact through MCP and the confidentiality filter on element tools."""
import json

from behave import given, then, when

import specflow_core as core
from d_mcp_helpers import SERVERS, call, parse


def objects(text):
    """List results arrive as concatenated JSON objects, one per item."""
    dec, pos, out = json.JSONDecoder(), 0, []
    while pos < len(text):
        obj, pos = dec.raw_decode(text, pos)
        out.append(obj)
        while pos < len(text) and text[pos].isspace():
            pos += 1
    return out


def element_file(element):
    return f"package P{element.replace('-', '')} {{ requirement <'{element}'> E{element.replace('-', '')} {{ doc /* x */ }} }}\n"


@given('the element "{element}" was added to the model and deleted again')
def added_and_deleted(context, element):
    w = context.world
    rel = "model/93_temporary.sysml"
    (w.root / rel).write_text(element_file(element), encoding="utf-8")
    w.commit("add temporary element")
    (w.root / rel).unlink()
    w.commit("delete temporary element")


@when('a proposal on the branch "{branch}" declares the ID "{element}"')
def proposal_declares(context, branch, element):
    context.branch = branch
    context.rejection = None
    try:
        context.commit = core.propose_edit("model/91_other.sysml", element_file(element), branch, "declare id", context.world.ws)
    except core.Rejected as e:
        context.rejection = str(e)


@then("the proposal is refused because the ID is already used")
def refused_used(context):
    assert context.rejection and "never reused" in context.rejection, context.rejection


@then("the proposal is refused because the ID does not follow the scheme")
def refused_scheme(context):
    assert context.rejection and "does not follow the scheme" in context.rejection, context.rejection


@then("nothing was committed on that branch")
def nothing_committed(context):
    branches = context.world.git("branch", "--list", context.branch).stdout.strip()
    assert not branches, branches


@then("the proposal is accepted as a draft commit")
def proposal_accepted(context):
    assert context.rejection is None, context.rejection
    assert context.world.git("rev-parse", context.branch).stdout.strip() == context.commit


@when('the agent calls the impact tool of the {server} server for "{element}"')
def call_impact(context, server, element):
    context.refused, context.reply = call(SERVERS[server], "impact", {"element_id": element})


@then("the impact result names downstream elements, scenarios and gates for re-approval")
def impact_result(context):
    assert not context.refused, context.reply
    rep = parse(context.reply)
    assert rep["downstream"] and rep["scenarios"] and rep["gates_needing_reapproval"], rep


@then("the impact request is refused as an unknown element")
def impact_unknown(context):
    assert context.refused and "unknown element ID" in context.reply, context.reply


@when('the agent reads, lists and searches the element "{element}" through the model server')
def element_tools(context, element):
    context.read = call(SERVERS["model"], "read_element", {"element_id": element})
    context.listed = call(SERVERS["model"], "list_elements", {})[1]
    context.found = call(SERVERS["model"], "search", {"query": element.split("-")[0]})[1]
    context.element = element


@then("the read is refused by the confidentiality rule")
def read_refused(context):
    refused, text = context.read
    assert refused and "excluded by confidentiality rule" in text, text


@then("neither the list nor the search contains that element")
def not_listed(context):
    for text in (context.listed, context.found):
        assert f'"{context.element}"' not in text, text
    assert objects(context.listed), "other elements stay visible"


@when("the agent lists the specs through the spec server")
def list_specs(context):
    context.refused, context.reply = call(SERVERS["spec"], "list_specs", {})


@then('no scenario of the feature file "{feature}" is listed')
def no_scenario_of(context, feature):
    assert not context.refused, context.reply
    files = {s["file"] for s in objects(context.reply)}
    assert files and feature not in files, files
