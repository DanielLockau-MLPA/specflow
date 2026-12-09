# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import syson_normalize as sn

SHORTHAND = """package P {
    action def A {
        action first;
        then action second;
        then action third {
            action altX { doc /* x */ }
        }
    }
}"""

SYSON = """package P {
\taction def A {
\t\taction first;
\t\tthen second;
\t\tthen third;
\t\taction second;
\t\taction third {
\t\t\taction altX { doc /* x */ }
\t\t}
\t}
}"""


def test_syson_form_is_folded_back_to_the_shorthand():
    assert sn.normalize_text(SYSON) == SHORTHAND
    assert sn.normalize_text(SHORTHAND) == SHORTHAND


def test_definition_before_the_reference_is_folded_too():
    text = "    action def A {\n        action first;\n        action second;\n        then second;\n    }"
    assert sn.normalize_text(text) == "    action def A {\n        action first;\n        then action second;\n    }"


def test_references_without_a_sibling_definition_stay():
    text = "    action def A {\n        then done;\n        then other;\n    }"
    assert sn.normalize_text(text) == text


def test_diff_reports_added_and_removed_names_and_is_empty_for_equal_text(tmp_path):
    root, pulled = tmp_path / "ws", tmp_path / "pulled"
    (root / "model").mkdir(parents=True)
    pulled.mkdir()
    (root / "model/a.sysml").write_text(SHORTHAND)
    (pulled / "a.sysml").write_text(SYSON)
    assert sn.diff_report(pulled, root)["a.sysml"]["identical"]
    (pulled / "a.sysml").write_text(SYSON.replace("altX", "altY"))
    report = sn.diff_report(pulled, root)["a.sysml"]
    assert not report["identical"] and report["added"] == ["action altY"] and report["removed"] == ["action altX"]
    (pulled / "b.sysml").write_text("package B {}")
    assert sn.diff_report(pulled, root)["b.sysml"]["new_file"]


def test_output_into_a_gated_path_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="gated"):
        sn._check_out(tmp_path / "model" / "x", tmp_path)
    sn._check_out(tmp_path / ".specflow" / "syson", tmp_path)
