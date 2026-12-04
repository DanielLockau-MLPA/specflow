# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Pluggable providers of the railguard check (SR-018).

The railguard compares two lists of function keys: the functions that exist (inventory) and the functions that were
executed while the scenarios ran (trace). Both lists come from providers. Without configuration the built-in Python
providers of exectrace.py are used. A project in another language configures external commands in
specs/railguard.json (part of the gated specification scope, because the gate evaluator executes the commands):

    {"inventory": ["python3", "tools/inventory.py"], "trace": ["python3", "tools/trace.py"]}

Both commands run in the workspace root with SPECFLOW_ROOT set; the trace command also gets SPECFLOW_TRACE_DIR, an empty
directory for its own files, and runs after the scenarios. Each prints one JSON object on stdout:

    inventory: {"schema": 1, "functions": ["<key>", ...]}
    trace:     {"schema": 1, "functions": ["<key>", ...], "complete": true}

Keys are opaque strings; the two providers and the allowlist have to agree on them. `complete: false` states that the
trace can miss functions that did run (sampled or partial program-counter traces, inlined code).
"""
import json
import os
import subprocess
from pathlib import Path

import exectrace

CONFIG = "specs/railguard.json"
SCHEMA = 1
TIMEOUT = 600


class ProviderError(Exception):
    pass


def load_config(root):
    """{'inventory': argv or None, 'trace': argv or None}; a malformed configuration is a ProviderError."""
    f = Path(root) / CONFIG
    if not f.exists():
        return {"inventory": None, "trace": None}
    try:
        cfg = json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ProviderError(f"{CONFIG} is not valid JSON: {e}") from e
    out = {}
    for name in ("inventory", "trace"):
        argv = cfg.get(name)
        if argv is not None and not (isinstance(argv, list) and argv and all(isinstance(a, str) for a in argv)):
            raise ProviderError(f"{CONFIG}: '{name}' must be a non-empty list of strings (an argv, no shell)")
        out[name] = argv
    return out


def run_provider(argv, root, name, trace_dir=None):
    """Run a provider command and return its validated JSON answer."""
    env = {**os.environ, "SPECFLOW_ROOT": str(root)}
    if trace_dir is not None:
        env["SPECFLOW_TRACE_DIR"] = str(trace_dir)
    try:
        done = subprocess.run(argv, cwd=root, env=env, capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ProviderError(f"railguard {name} provider {argv[0]} could not run: {e}") from e
    if done.returncode != 0:
        raise ProviderError(f"railguard {name} provider failed with exit code {done.returncode}: {done.stderr.strip()[:300]}")
    try:
        answer = json.loads(done.stdout)
    except ValueError as e:
        raise ProviderError(f"railguard {name} provider did not print JSON: {e}") from e
    if not isinstance(answer, dict) or answer.get("schema") != SCHEMA:
        raise ProviderError(f"railguard {name} provider must print a JSON object with schema {SCHEMA}")
    functions = answer.get("functions")
    if not isinstance(functions, list) or not all(isinstance(k, str) for k in functions):
        raise ProviderError(f"railguard {name} provider must print 'functions' as a list of strings")
    return answer


def inventory(root):
    """The functions that exist, from the configured provider or the built-in Python one."""
    argv = load_config(root)["inventory"]
    if argv is None:
        return exectrace.inventory()
    return set(run_provider(argv, root, "inventory")["functions"])


def collect(root, trace_dir):
    """(executed functions, complete) after a run; (None, True) when nothing was traced."""
    argv = load_config(root)["trace"]
    if argv is None:
        return exectrace.merge(trace_dir), True
    answer = run_provider(argv, root, "trace", trace_dir)
    return sorted(set(answer["functions"])), answer.get("complete", True) is not False
