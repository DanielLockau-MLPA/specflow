# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 17: signed decision log entries."""
import asyncio
import contextlib
import io

from behave import given, then, when

import confirm_oob
import decision_signatures
import gate
import specflow_core as core

FIELDS = ("model", "review", ["alice"], "Which option?", "Take option A.", "It is the simplest.", [])


def log_path(w):
    return w.root / "decisions/model.md"


async def wait_for_request(ws):
    for _ in range(100):
        files = list(confirm_oob.pending_dir(ws).glob("*.json"))
        if files:
            return files[0].stem
        await asyncio.sleep(0.05)
    raise AssertionError("no pending request")


def signed_decision(w, decision, key):
    stage, kind, participants, question, _, rationale, affected = FIELDS
    message, on = core.decision_confirmation(stage, kind, participants, question, decision, rationale, affected, [],
                                            "decided", None, w.ws)

    async def flow():
        task = asyncio.create_task(confirm_oob.confirm(None, message, 2, w.ws))
        request_id = await wait_for_request(w.ws)
        confirm_oob.sign_decision(w.ws, request_id, "approve", w.keys.private("alice"))
        return await task

    record = asyncio.run(flow())
    return core.record_decision(stage, kind, participants, question, decision, rationale, affected, w.ws,
                                confirmation=record, on=on, request_key=key)


def unsigned_decision(w, decision, key):
    stage, kind, participants, question, _, rationale, affected = FIELDS
    return core.record_decision(stage, kind, participants, question, decision, rationale, affected, w.ws, request_key=key)


@given("the decision log holds an unsigned entry from before signatures existed")
def legacy_entry(context):
    unsigned_decision(context.world, "Legacy decision.", "legacy")


@when("a registered human confirms a decision out-of-band and the agent records it")
@given("a registered human confirmed and the agent recorded a decision")
def human_confirmed(context):
    context.entry = signed_decision(context.world, "Take option A.", "signed")


@when("the agent records a decision that was confirmed without a signature")
@given("the agent has recorded a decision that was confirmed without a signature")
def unsigned_later(context):
    context.unsigned = unsigned_decision(context.world, "Take option B.", "later")


@when("the signed entry is edited afterwards")
def edit_signed(context):
    log = log_path(context.world)
    log.write_text(log.read_text(encoding="utf-8").replace("Take option A.", "Take option C."), encoding="utf-8")


@then("the entry stores the confirming principal and the confirmation signature")
def stores_signature(context):
    text = log_path(context.world).read_text(encoding="utf-8")
    assert "- confirmed-by: alice\n" in text
    assert "- confirmation-signature: " in text and "- confirmed-key: " in text


def verify_cli(context):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        context.exit_code = decision_signatures.main(["verify"])
    context.report = core.verify_decisions(context.world.ws)


@then("the decision verification reports the confirmed entry as signed and the earlier ones as legacy without problems")
def one_and_one(context):
    verify_cli(context)
    r = context.report
    assert (r["signed"], r["problems"]) == (1, []) and r["legacy"] >= 1, r
    assert context.exit_code == 0


@then("the decision verification reports the entry as invalid")
def reports_invalid(context):
    verify_cli(context)
    assert any("invalid" in p for p in context.report["problems"]), context.report


@then("the decision verification command exits with an error")
def exits_with_error(context):
    assert context.exit_code == 1


@then("the decision verification reports the unsigned entry as a problem")
def reports_unsigned(context):
    verify_cli(context)
    assert any("unsigned" in p for p in context.report["problems"]), context.report
    assert context.exit_code == 1


@given('the gate "{gate_id}" has the decision signature option {option}')
def set_option(context, gate_id, option):
    context.world.set_gate(gate_id, decision_signatures=(option == "enabled"))


@when('the gate "{gate_id}" is evaluated')
def evaluate_gate(context, gate_id):
    context.gate_report = gate.evaluate(gate_id, context.world.ws)


@then("the evaluation {mention} the decision log")
def gate_mentions(context, mention):
    found = any("decision log" in p for p in context.gate_report["problems"])
    assert found == (mention == "mention"), context.gate_report["problems"]
