# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of 13_pluggable_railguard.feature."""
import json
import sys
import tempfile
from pathlib import Path

from behave import given, then, when

import exectrace
import gate as gatelib
import railguard
import specrun
import tracecheck

BEHAVIOUR = {
    "prints text instead of JSON": "print('not json')",
    "prints another schema version": "print(json.dumps({'schema': 2, 'functions': []}))",
    "prints a non-text function key": "print(json.dumps({'schema': 1, 'functions': [1]}))",
    "exits with an error": "sys.exit(3)",
}


def project(context):
    if not hasattr(context, "provider_dir"):
        context.provider_dir = tempfile.TemporaryDirectory(prefix="specflow-provider-")
        context.add_cleanup(context.provider_dir.cleanup)
    return Path(context.provider_dir.name)


def provider(root, name, body):
    script = root / f"{name}.py"
    script.write_text(f"import json, sys\n{body}\n", encoding="utf-8")
    return [sys.executable, str(script)]


def configure(root, config):
    (root / "specs").mkdir(exist_ok=True)
    (root / railguard.CONFIG).write_text(json.dumps(config), encoding="utf-8")


@given("a project without railguard provider configuration")
def unconfigured(context):
    context.root = project(context)


@then("the inventory is the one of the built-in Python provider")
def builtin_inventory(context):
    assert railguard.inventory(context.root) == exectrace.inventory()


@then("the trace is read from the trace directory of the run")
def builtin_trace(context):
    trace_dir = context.root / "trace"
    trace_dir.mkdir()
    (trace_dir / "1.json").write_text(json.dumps(["tools/a.py:f"]), encoding="utf-8")
    assert railguard.collect(context.root, trace_dir) == (["tools/a.py:f"], True)


@given('a project whose railguard providers report the functions "{a}" and "{b}" and a trace that entered only "{c}"')
def configured_providers(context, a, b, c):
    root = project(context)
    context.provider_config = {
        "inventory": provider(root, "inventory", f"print(json.dumps({{'schema': 1, 'functions': ['{a}', '{b}']}}))"),
        "trace": provider(root, "trace", f"print(json.dumps({{'schema': 1, 'functions': ['{c}'], 'complete': True}}))")}
    context.root = root


@given("the trace provider states that its trace is incomplete")
def trace_incomplete(context):
    root = project(context)
    context.provider_config["trace"] = provider(
        root, "trace", "print(json.dumps({'schema': 1, 'functions': ['x'], 'complete': False}))")


@when("the railguard check is evaluated with the configured providers")
def evaluate_configured(context):
    configure(context.root, context.provider_config)
    executed, context.complete = railguard.collect(context.root, context.root / "trace")
    context.report = exectrace.report(executed, context.root, railguard.inventory(context.root), context.complete)


@then("the trace is recorded as incomplete")
def recorded_incomplete(context):
    assert context.complete is False and context.report["trace_complete"] is False


@then('the report notes that the trace is incomplete')
def report_notes_incomplete(context):
    assert any("incomplete" in line for line in exectrace.describe(context.report)), exectrace.describe(context.report)


@given("a project with a railguard inventory provider that {behaviour}")
def misbehaving_provider(context, behaviour):
    root = project(context)
    argv = ["no-such-program-for-specflow"] if behaviour == "is not an installed program" \
        else provider(root, "inventory", BEHAVIOUR[behaviour])
    configure(root, {"inventory": argv})
    context.root = root


@when("the railguard inventory is requested")
def inventory_requested(context):
    context.error = None
    try:
        railguard.inventory(context.root)
    except railguard.ProviderError as e:
        context.error = e


@then("the provider is refused with a message about {reason}")
def refused_about(context, reason):
    assert context.error is not None and reason in str(context.error), context.error


@given("a project whose provider command is a single shell string")
def shell_string(context):
    root = project(context)
    configure(root, {"inventory": "python3 inventory.py"})
    context.root = root


@when("the railguard configuration is loaded")
def configuration_loaded(context):
    context.error = None
    try:
        railguard.load_config(context.root)
    except railguard.ProviderError as e:
        context.error = e


@then("the configuration is refused as not being an argument list")
def refused_argv(context):
    assert context.error is not None and "argv" in str(context.error), context.error


@given("the railguard inventory provider of the project fails")
def project_provider_fails(context):
    world = context.world
    configure(world.root, {"inventory": provider(world.root, "failing", "sys.exit(1)")})
    world.commit("configure a failing railguard provider")


@when('I evaluate gate "{gate}" on the recorded run')
def evaluate_recorded(context, gate):
    world = context.world
    results = [{"scenario": s["name"], "location": f"specs/features/{s['file']}:{s['line']}", "tags": s["tags"],
                "status": "passed", "duration": 0.0, "detail": ""} for s in tracecheck.load_scenarios()]
    specrun.record(world.ws, results, sorted(exectrace.inventory()))
    context.report = gatelib.evaluate(gate, world.ws)


@then("the failed provider is reported as a gate problem")
def closed_by_provider(context):
    assert not context.report["open"]
    assert any("railguard inventory provider failed" in p for p in context.report["problems"]), context.report["problems"]
