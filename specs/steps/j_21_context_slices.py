# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 21: bounded context slices."""
import contextlib
import io

from behave import then, when

import context as context_slice
from d_mcp_helpers import SERVERS, call, parse


@when('the agent calls the context tool of the {server} server for "{element}" with depth {depth:d}')
def call_context(context, server, element, depth):
    context.refused, context.reply = call(SERVERS[server], "context", {"element_id": element, "depth": depth})


@then("the context result lists neighbours with their relation and distance")
def has_neighbours(context):
    assert not context.refused, context.reply
    rep = parse(context.reply)
    assert rep["elements"] and all(e["relation"] and e["distance"] >= 1 for e in rep["elements"]), rep


@then("the context result lists the scenarios tagged with the slice")
def has_scenarios(context):
    assert parse(context.reply)["scenarios"], context.reply


@then("the context result is marked as bounded")
def is_bounded(context):
    rep = parse(context.reply)
    assert "truncated" in rep and len(rep["elements"]) <= context_slice.MAX_ELEMENTS, rep


@then("the context result reports depth {depth:d}")
def reports_depth(context, depth):
    assert not context.refused, context.reply
    assert parse(context.reply)["depth"] == depth, context.reply


@then("the context request is refused as an unknown element")
def context_unknown(context):
    assert context.refused and "unknown element ID" in context.reply, context.reply


@then("the context result contains no excluded element")
def no_excluded(context):
    assert not context.refused, context.reply
    rep = parse(context.reply)
    assert rep["elements"] and not [e for e in rep["elements"] if e["id"].startswith("SR-")], rep


@then("the context result counts the elements hidden by the confidentiality rule")
def counts_hidden(context):
    assert parse(context.reply)["hidden_by_confidentiality"] > 0, context.reply


@when('the context command is run for "{element}"')
def run_command(context, element):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        context.exit_code = context_slice.main([element])
    context.printed = out.getvalue()


@then("the printed slice starts with the element and lists its neighbours")
def printed_slice(context):
    lines = context.printed.splitlines()
    assert context.exit_code == 0 and lines[0].startswith("SR-022 "), context.printed
    assert any(line.strip().startswith("[1]") for line in lines[1:]), context.printed
