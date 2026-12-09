# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Steps of feature 18: use case pattern without unnamed usages."""
import tempfile
from pathlib import Path

from behave import given, then, when

import migrate_use_cases
import validate_model

OLD = """package P {
    use case <'UC-01'> Elicit {
        subject system : ProjectSystem { perform main.record; }
        actor ai : AiAgent { perform main.ask; perform altBad; }
        action main {
            action ask;
            then action record;
        }
        action altBad {
            doc /* From ask: bad input. */
        }
        action altOther { doc /* Somewhere. */ }
    }
}
"""


@given("a use case that contains perform statements")
def old_use_case(context):
    context.source = OLD


UNKNOWN = """package P {
    use case <'UC-02'> Draft {
        subject system : ProjectSystem;
        actor ai : AiAgent;
        action main {
            action ask {
                ref part performer_nobody :> nobody;
            }
        }
    }
}
"""


@given("a use case with a performer reference to a name that is neither subject nor actor")
def unknown_performer(context):
    context.source = UNKNOWN


@when("the model is checked for unknown performers")
def check_unknown(context):
    context.findings = validate_model._unknown_performers("a.sysml", context.source)


@when("the use case is migrated with named performer references")
def migrate_refs(context):
    context.left = []
    context.migrated = migrate_use_cases.migrate_text(context.source, left=context.left, performers=True)


@then("each performed step holds a named reference to its performer")
def refs_nested(context):
    text = context.migrated
    assert text.index("action ask {") < text.index("ref part performer_ai :> ai;") < text.index("action altBad {")
    assert text.index("then action record {") < text.index("ref part performer_system :> system;")


@then("the performer documentation is gone from the actors")
def no_performer_docs(context):
    assert "Performs:" not in context.migrated and "perform " not in context.migrated


@then("migrating the result again with named performer references changes nothing")
def idempotent_refs(context):
    assert migrate_use_cases.migrate_text(context.migrated, performers=True) == context.migrated


@then("one warning names the unknown performer and the use case")
def unknown_warning(context):
    assert [(f["code"], f["element"]) for f in context.findings] == [("unknown-performer", "UC-02")], context.findings
    assert "nobody" in context.findings[0]["message"]


@given("a workspace model with a use case that contains perform statements")
def old_workspace(context):
    context.root = Path(tempfile.mkdtemp(prefix="specflow-uc-"))
    (context.root / "model").mkdir()
    (context.root / "model/a.sysml").write_text(OLD, encoding="utf-8")


@when("the model is checked for unnamed usages")
def check_unnamed(context):
    context.findings = validate_model._unnamed_usages("a.sysml", context.source)


@when("the use case is migrated")
def migrate(context):
    context.left = []
    context.migrated = migrate_use_cases.migrate_text(context.source, left=context.left)


@when("the migration renames an action")
def migration_renames(context):
    original = migrate_use_cases.migrate_text
    migrate_use_cases.migrate_text = lambda text, mapping=None, left=None, performers=False: text.replace("altOther", "altRenamed")
    try:
        migrate_use_cases.migrate(context.root)
        context.error = None
    except SystemExit as e:
        context.error = str(e)
    finally:
        migrate_use_cases.migrate_text = original


@then("one warning per perform statement names the use case")
def warnings_per_perform(context):
    assert [f["code"] for f in context.findings] == ["unnamed-usage"] * 3, context.findings
    assert {f["element"] for f in context.findings} == {"UC-01"}


@then("the use case contains no perform statement")
def no_perform(context):
    assert "perform" not in context.migrated


@then("the performers are named in the documentation of the actor")
def performers_documented(context):
    assert "doc /* Performs: ask, altBad. */" in context.migrated


@then("the alternative flow is nested in the step that its documentation names")
def alternative_nested(context):
    text = context.migrated
    assert text.index("action ask {") < text.index("action altBad {") < text.index("then action record;")


@then("checking the migrated use case reports no unnamed usage")
def migrated_clean(context):
    assert validate_model._unnamed_usages("a.sysml", context.migrated) == []


@then("the alternative flow without a named step is listed and stays where it was")
def alternative_left(context):
    assert context.left == ["UC-01.altOther"]
    assert context.migrated.index("then action record;") < context.migrated.index("action altOther")


@then("migrating the result again changes nothing")
def idempotent(context):
    assert migrate_use_cases.migrate_text(context.migrated) == context.migrated


@then("the migration aborts because action names changed")
def aborted(context):
    assert context.error and "action names changed" in context.error, context.error
