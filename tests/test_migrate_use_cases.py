# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import migrate_use_cases as mig
import validate_model

OLD = """package P {
    use case <'UC-01'> Elicit {
        subject system : ProjectSystem { perform main.record; }
        actor ai : AiAgent { perform main.ask; perform altBad; }
        action main {
            action ask;
            then action record;
        }
        // Failure
        action altBad {
            doc /* From ask: bad input. */
        }
        action altOther { doc /* Somewhere. */ }
    }
}
"""


def test_perform_becomes_doc_and_alternative_is_nested():
    left = []
    new = mig.migrate_text(OLD, left=left)
    assert "perform" not in new
    assert "doc /* Performs: ask, altBad. */" in new
    assert "then action record;" in new
    assert new.index("action ask {") < new.index("action altBad {") < new.index("then action record;")
    assert left == ["UC-01.altOther"]
    assert mig.migrate_text(new) == new


def test_map_nests_an_alternative_without_from():
    new = mig.migrate_text(OLD, {"UC-01.altOther": "record"})
    assert "then action record {" in new and "altOther" in new.split("then action record {")[1]


def test_unnamed_usage_warning_names_the_use_case():
    found = validate_model._unnamed_usages("m.sysml", OLD)
    assert [f["code"] for f in found] == ["unnamed-usage"] * 3 and found[0]["element"] == "UC-01"
    assert validate_model._unnamed_usages("m.sysml", mig.migrate_text(OLD)) == []


def test_migration_aborts_when_an_action_name_changes(monkeypatch, tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model/a.sysml").write_text(OLD)
    monkeypatch.setattr(mig, "migrate_text", lambda text, mapping=None, left=None, performers=False: text.replace("altOther", "altX"))
    with pytest.raises(SystemExit, match="action names changed"):
        mig.migrate(tmp_path)


def test_performers_become_named_references_in_the_steps():
    left = []
    new = mig.migrate_text(OLD, {"UC-01.altOther": "record"}, left, performers=True)
    assert "Performs:" not in new and "perform " not in new and left == []
    assert "subject system : ProjectSystem;" in new and "actor ai : AiAgent;" in new
    assert "action ask {\n                ref part performer_ai :> ai;" in new
    assert "then action record {\n                ref part performer_system :> system;" in new
    assert mig.migrate_text(new, performers=True) == new
    assert validate_model._unknown_performers("m.sysml", new) == []


def test_unknown_performer_is_warned():
    text = "use case <'UC-01'> A {\n actor ai : X;\n action main {\n action s { ref part performer_bob :> bob; }\n }\n}\n"
    found = validate_model._unknown_performers("m.sysml", text)
    assert [f["code"] for f in found] == ["unknown-performer"] and found[0]["element"] == "UC-01"


def test_migration_accepts_the_syson_step_form():
    syson = OLD.replace("then action record;", "then record;\n            action record;")
    assert mig.migrate_text(syson) == mig.migrate_text(OLD)

