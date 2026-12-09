# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 22: SysON export normalisation and difference report."""
import contextlib
import io
import json
import tempfile
from pathlib import Path

from behave import given, then, when

import syson_normalize

REPO_FORM = """package P {
    use case <'UC-01'> Elicit {
        subject system : ProjectSystem;
        action main {
            action ask;
            then action record {
                doc /* Record. */
            }
        }
    }
}
"""

SYSON_FORM = """package P {
\tuse case <'UC-01'> Elicit {
\t\tsubject system : ProjectSystem;
\t\taction main {
\t\t\taction ask;
\t\t\tthen record;
\t\t\taction record {
\t\t\t\tdoc /* Record. */
\t\t\t}
\t\t}
\t}
}
"""


def _workspace(context, pulled):
    context.root = Path(tempfile.mkdtemp(prefix="specflow-syson-"))
    (context.root / "model").mkdir()
    (context.root / "model/a.sysml").write_text(REPO_FORM, encoding="utf-8")
    context.pulled = context.root / "pulled"
    context.pulled.mkdir()
    (context.pulled / "a.sysml").write_text(pulled, encoding="utf-8")


def _run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = syson_normalize.main(list(args))
    return code, out.getvalue()


@given("a SysON export in which a step is split and tabs are used")
def split_export(context):
    _workspace(context, SYSON_FORM)


@given("a model file and its SysON export in the split notation")
def split_identical(context):
    _workspace(context, SYSON_FORM)


@given("a model file and a SysON export with an additional action")
def split_with_addition(context):
    _workspace(context, SYSON_FORM.replace("\t\t\taction ask;\n", "\t\t\taction ask;\n\t\t\taction extra;\n"))


@when("the export is normalised with the syson command")
def normalise(context):
    context.code, context.output = _run("normalize", str(context.pulled / "a.sysml"))


@when("the export is normalised into the model directory")
def normalise_into_model(context):
    try:
        _run("normalize", str(context.pulled / "a.sysml"), "--out", str(context.root / "model"), "--root", str(context.root))
        context.error = None
    except SystemExit as e:
        context.error = str(e)


@when("the difference report is requested with the syson command")
def report(context):
    context.code, context.output = _run("diff", str(context.pulled), "--root", str(context.root), "--json")
    context.report = json.loads(context.output)["a.sysml"]


@then('the step is a single "then action" statement')
def single_statement(context):
    assert "then action record {" in context.output
    assert "then record;" not in context.output
    assert context.output.count("action record") == 1


@then("the indentation uses spaces only")
def spaces_only(context):
    assert "\t" not in context.output


@then("normalising the result again changes nothing")
def normalise_twice(context):
    once = context.output.rstrip("\n")
    assert syson_normalize.normalize_text(once) == once


@then("the report lists the file as identical")
def identical(context):
    assert context.report["identical"], context.report["diff"]


@then("the command exits successfully")
def exit_ok(context):
    assert context.code == 0


@then("the command exits with a failure status")
def exit_failed(context):
    assert context.code == 1


@then("the report lists the additional action as added")
def added(context):
    assert any("extra" in item for item in context.report["added"]), context.report
    assert context.report["removed"] == []


@then("the report contains a unified diff")
def has_diff(context):
    assert any(line.startswith("+") and "extra" in line for line in context.report["diff"])


@then("the normaliser refuses because the path is gated")
def refused(context):
    assert context.error and "gated path" in context.error, context.error
    assert not (context.root / "model/a.sysml.normalized").exists()
    assert (context.root / "model/a.sysml").read_text(encoding="utf-8") == REPO_FORM
