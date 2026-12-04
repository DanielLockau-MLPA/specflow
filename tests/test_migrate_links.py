# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import arch
import migrate_links
import pilot

OLD = """package P {
    doc /* d */
    requirement <'N-001'> Need1 { doc /* n */ }
    requirement <'SR-001'> Sys1 { doc /* s */ }
    use case <'UC-01'> Case1 { doc /* u */ }
    dependency 'SR-001 derives N-001' from Sys1 to Need1;
    dependency 'UC-01 covers N-001' from Case1 to Need1; // kept
}
"""


def test_migration_keeps_the_links_and_is_idempotent():
    new = migrate_links.migrate_text(OLD)
    assert "#derivation connection 'SR-001 derives N-001'" in new
    assert "end #original ::> Need1;" in new and "end #derive ::> Sys1;" in new
    assert "#Covers dependency 'UC-01 covers N-001' from Case1 to Need1; // kept" in new
    assert new.count("private import RequirementDerivation::*;") == 1 and new.count("private import TraceMetadata::*;") == 1
    assert migrate_links.link_counts([new]) == migrate_links.link_counts([OLD])
    assert migrate_links.migrate_text(new) == new


def test_both_notations_give_the_same_trace_links():
    model_old, model_new = {"a": OLD}, {"a": migrate_links.migrate_text(OLD)}
    names, _info = arch.ids_and_names(model_old)
    assert sorted(arch.trace_links(model_old, names)) == sorted(arch.trace_links(model_new, names)) != []


def test_derivation_with_several_derived_ends_gives_one_link_each():
    text = "#derivation connection 'DR-1 derives SR-1' { end #original ::> A; end #derive ::> B; end #derive ::> C; }"
    assert arch.link_statements(text) == [("DR-1 derives SR-1", "B", "A"), ("DR-1 derives SR-1", "C", "A")]


def test_unknown_verbs_stay_plain_dependencies():
    text = "    dependency 'X-1 relates Y-1' from A to B;\n"
    assert migrate_links.migrate_text(text) == text


def test_pilot_findings_are_mapped_back_to_file_and_line():
    text, ranges = pilot.combine({"b.sysml": "b1\nb2\n", "a.sysml": "a1\na2\na3"})
    assert text == "a1\na2\na3\nb1\nb2\n" and ranges == [(1, "a.sysml", 3), (4, "b.sysml", 2)]
    out = "Reading x...\n@@ERROR\t2\tbad thing\n@@WARNING\t5\tmeh\n@@ERROR\tx\toops\n"
    found = pilot.parse_output(out, ranges)
    assert [(f["file"], f["line"], f["severity"]) for f in found] == [("a.sysml", 2, "error"), ("b.sysml", 2, "warning"),
                                                                       ("a.sysml", 1, "error")]


@pytest.mark.skipif(not pilot.installed(), reason="OMG Pilot not installed (uv run python tools/pilot.py install)")
def test_pilot_rejects_a_missing_derivation_target_and_accepts_a_valid_one():
    ok = "package P { private import RequirementDerivation::*; requirement a; requirement b;" \
         " #derivation connection d { end #original ::> a; end #derive ::> b; } }"
    bad = ok.replace("::> b;", "::> missing;")
    assert not [f for f in pilot.backend({"m.sysml": ok}) if f["severity"] == "error"]
    assert [f for f in pilot.backend({"m.sysml": bad}) if f["severity"] == "error"]
