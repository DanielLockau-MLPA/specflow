# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import exectrace
import railguard


def configure(root, **cfg):
    (root / "specs").mkdir(exist_ok=True)
    (root / railguard.CONFIG).write_text(json.dumps(cfg), encoding="utf-8")


def script(root, name, body):
    f = root / name
    f.write_text(f"import json, os, sys\n{body}\n", encoding="utf-8")
    return [sys.executable, str(f)]


def test_without_configuration_the_python_providers_are_used(tmp_path):
    assert railguard.inventory(tmp_path) == exectrace.inventory()
    assert railguard.collect(tmp_path, tmp_path / "none") == (None, True)


def test_external_providers_supply_inventory_and_trace(tmp_path):
    inv = script(tmp_path, "inv.py", 'print(json.dumps({"schema": 1, "functions": ["a", "b", "c"]}))')
    trace = script(tmp_path, "trace.py", 'assert os.path.isabs(os.environ["SPECFLOW_TRACE_DIR"])\n'
                   'print(json.dumps({"schema": 1, "functions": ["b", "a", "a"], "complete": False}))')
    configure(tmp_path, inventory=inv, trace=trace)
    assert railguard.inventory(tmp_path) == {"a", "b", "c"}
    executed, complete = railguard.collect(tmp_path, tmp_path / "t")
    assert executed == ["a", "b"] and complete is False
    rep = exectrace.report(executed, tmp_path, railguard.inventory(tmp_path), complete)
    assert rep["trace_complete"] is False and rep["unexecuted"] == ["c"]
    assert any("incomplete" in line for line in exectrace.describe(rep))


@pytest.mark.parametrize("body", ["print('not json')", "print(json.dumps({'schema': 2, 'functions': []}))",
                                  "print(json.dumps({'schema': 1, 'functions': [1]}))", "sys.exit(3)"])
def test_a_misbehaving_provider_is_an_error(tmp_path, body):
    configure(tmp_path, inventory=script(tmp_path, "bad.py", body))
    with pytest.raises(railguard.ProviderError):
        railguard.inventory(tmp_path)


def test_a_malformed_configuration_is_an_error(tmp_path):
    configure(tmp_path, inventory="python3 inv.py")
    with pytest.raises(railguard.ProviderError, match="argv"):
        railguard.load_config(tmp_path)
