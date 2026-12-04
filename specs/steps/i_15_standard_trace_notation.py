# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of 15_standard_trace_notation.feature."""
import tempfile
from pathlib import Path

from behave import given, then, when

import arch
import ci
import gate as gatelib
import migrate_links
import pilot

PLAIN_MODEL = """package P {
    dependency 'SR-001 derives N-001' from Req to Need;
    dependency 'UC-01 covers N-001' from Case to Need;
    dependency 'UC-01 mentions N-001' from Case to Need;
}
"""


def patch(context, module, name, value):
    original = getattr(module, name)
    setattr(module, name, value)
    context.add_cleanup(setattr, module, name, original)


def link_text(notation, label, source, target):
    if notation == "plain dependency":
        return f"dependency '{label}' from {source} to {target};"
    verb = label.split()[1]
    if verb == "derives":
        return f"#derivation connection '{label}' {{ end #original ::> {target}; end #derive ::> {source}; }}"
    return f"#{verb[0].upper()}{verb[1:]} dependency '{label}' from {source} to {target};"


@given('the link "{label}" from "{source}" to "{target}" written in the {notation} notation')
def link_written(context, label, source, target, notation):
    context.model_text = link_text(notation, label, source, target)


@then('the tools read exactly the link "{label}" from "{source}" to "{target}"')
def tools_read_link(context, label, source, target):
    assert arch.link_statements(context.model_text) == [(label, source, target)], arch.link_statements(context.model_text)


@given("a model in the plain dependency notation with a derives link, a covers link and a link with an unknown verb")
def plain_model(context):
    context.model_text = PLAIN_MODEL


@when("the model text is migrated")
def migrate_text(context):
    context.before = context.model_text
    context.model_text = migrate_links.migrate_text(context.before)


@then("the set of links is unchanged")
def links_unchanged(context):
    assert migrate_links.link_counts([context.before]) == migrate_links.link_counts([context.model_text])
    assert sum(migrate_links.link_counts([context.model_text]).values()) == 3


@then("the derives link is a derivation connection and the covers link is annotated")
def standard_notation(context):
    text = context.model_text
    assert "#derivation connection 'SR-001 derives N-001'" in text and "#Covers dependency 'UC-01 covers N-001'" in text, text
    assert "import RequirementDerivation::*" in text and "import TraceMetadata::*" in text, text


@then("the link with the unknown verb stays a plain dependency")
def unknown_verb_plain(context):
    assert "    dependency 'UC-01 mentions N-001'" in context.model_text, context.model_text


@then("migrating the migrated text again changes nothing")
def migration_idempotent(context):
    assert migrate_links.migrate_text(context.model_text) == context.model_text


@when("the project model is migrated")
def migrate_project(context):
    context.changed = migrate_links.migrate(context.world.root)


@then("no file changes")
def no_file_changes(context):
    assert context.changed == {}, sorted(context.changed)


@given('the model files "{first}" with {n1:d} lines and "{second}" with {n2:d} lines')
def two_files(context, first, n1, second, n2):
    context.docs = {first: "x\n" * n1, second: "y\n" * n2}


@when("the reference validator reports an error on line {line:d} of the combined text")
def reference_validator_reports(context, line):
    text, ranges = pilot.combine(context.docs)
    context.combined_lines = text.count("\n")
    context.findings = pilot.parse_output(f"library chatter\n@@ERROR\t{line}\tcannot resolve X\n", ranges)


@then('the finding names "{path}" line {line:d}')
def finding_names(context, path, line):
    (finding,) = context.findings
    assert (finding["file"], finding["line"], finding["severity"]) == (path, line, "error"), finding
    assert context.combined_lines == sum(t.count("\n") for t in context.docs.values())


@given("a kernel download whose checksum differs from the pinned one")
def wrong_checksum(context):
    tmp = Path(tempfile.mkdtemp(prefix="specflow-kernel-"))
    patch(context, pilot, "KERNEL", tmp / "kernel")
    patch(context, pilot.urllib.request, "urlretrieve", lambda url, target: Path(target).write_bytes(b"not the kernel"))
    context.kernel_dir = tmp / "kernel"


@when("the reference validator is installed")
def install_pilot(context):
    try:
        pilot.install()
        context.install_error = None
    except RuntimeError as e:
        context.install_error = str(e)


@then("the installation fails with a checksum mismatch and nothing is unpacked")
def install_rejected(context):
    assert context.install_error and "checksum mismatch" in context.install_error, context.install_error
    assert not context.kernel_dir.exists()


@given('the reference validator is in the state "{state}"')
def reference_validator_state(context, state):
    errors = [{"file": "model/a.sysml", "line": 3, "severity": "error", "message": "cannot resolve X"}]
    patch(context, pilot, "installed", lambda: state != "not installed")
    patch(context, pilot, "backend", lambda docs: errors if state == "reporting an error" else [])


@when("a gate with the pilot option is evaluated")
def pilot_option(context):
    context.pilot_problems = gatelib.pilot_problems(context.world.ws)


@then("the pilot option yields {result}")
def pilot_option_result(context, result):
    assert bool(context.pilot_problems) == (result == "a problem"), context.pilot_problems


@given("the reference validator is missing")
def pilot_missing(context):
    context.installs = []
    patch(context, pilot, "installed", lambda: False)
    patch(context, pilot, "install", lambda: context.installs.append("install"))


@when("the CI prepares the checks")
def ci_prepares(context):
    ci.ensure_pilot()


@then("the CI installs the reference validator")
def ci_installed(context):
    assert context.installs == ["install"]


@then("the CI model validation step uses the reference validator")
def ci_validate_pilot(context):
    assert "--pilot" in dict(ci.verify_steps())["validate"]
