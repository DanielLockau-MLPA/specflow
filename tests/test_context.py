# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import context
import specflow_core as core


def test_slice_grows_with_depth_and_lists_scenarios():
    one, two = context.build("SR-022", 1), context.build("SR-022", 2)
    assert {e["distance"] for e in one["elements"]} == {1}
    assert len(two["elements"]) > len(one["elements"]) and two["scenarios"]
    assert all(e["relation"] for e in two["elements"])


def test_depth_is_capped_and_unknown_element_refused():
    assert context.build("SR-022", 99)["depth"] == context.MAX_DEPTH
    with pytest.raises(core.Rejected):
        context.build("SR-999")


def test_size_cap_reports_truncation():
    rep = context.build("SR-022", 3, max_elements=2)
    assert len(rep["elements"]) == 2 and rep["truncated"]
