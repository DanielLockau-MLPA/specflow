# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""CI entry point (DR-039, DR-040). The hosted workflow only calls this file, so the same checks run locally.

  uv run python tools/ci.py verify              lint, unit tests, model validation, trace check, fresh scenario run
  uv run python tools/ci.py gates --base <rev>  gates G1-G4 against a trust anchor read from <rev>
  uv run python tools/ci.py plan --target main  print which jobs a change into <target> must pass

`gates` reads approvals/keys, roles.json and gates.json from the base revision (SPECFLOW_TRUST_REF), never from the
change under review. Exit code is non-zero if any step fails; all steps run so one report shows every failure.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import pilot

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
GATES = ("G1", "G2", "G3", "G4")
PROTECTED_TARGETS = ("main",)


def workspace():
    return Path(os.environ.get("SPECFLOW_ROOT") or ROOT)


def specflow(*args):
    return ["uv", "run", "python", str(TOOLS / "specflow.py"), *args]


def verify_steps():
    return [
        ("ruff", ["uv", "run", "ruff", "check", "."]),
        ("pytest", ["uv", "run", "pytest", "-q"]),
        ("validate", specflow("validate", "--pilot")),
        ("trace", specflow("trace")),
        ("scenarios", specflow("run")),
    ]


def gate_steps():
    return [(g, specflow("gate", g, *(["--run"] if g == "G4" else []))) for g in GATES]


def jobs_for(target):
    """Jobs a change into `target` must pass: every change gets `verify`; protected branches also get `gates`."""
    return ["verify", "gates"] if target in PROTECTED_TARGETS else ["verify"]


def resolve_base(base):
    r = subprocess.run(["git", "rev-parse", "--verify", f"{base}^{{commit}}"], cwd=workspace(), capture_output=True, text=True, check=False)
    if r.returncode:
        raise SystemExit(f"base revision not found: {base} (fetch it, e.g. with fetch-depth: 0)")
    return r.stdout.strip()


def run_steps(steps, env=None):
    failed = []
    for name, cmd in steps:
        print(f"::group::{name}", flush=True)
        rc = subprocess.call(cmd, cwd=workspace(), env=env)
        print("::endgroup::", flush=True)
        print(f"{'ok  ' if rc == 0 else 'FAIL'} {name}", flush=True)
        if rc:
            failed.append(name)
    if failed:
        print(f"failed: {', '.join(failed)}")
    return 1 if failed else 0


def ensure_pilot():
    """The OMG Pilot validates the model in CI (DR-041); download the pinned kernel when it is not installed."""
    if not pilot.installed():
        pilot.install()


def main(argv):
    p = argparse.ArgumentParser(prog="ci", description="Single entry point of the CI workflow.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="checks for every pull request: ruff, pytest, validate, trace, fresh spec run")
    g = sub.add_parser("gates", help="evaluate G1-G4 with the trust anchor read from the base revision")
    g.add_argument("--base", required=True, help="revision that supplies the trust anchor (the PR base)")
    pl = sub.add_parser("plan", help="print the jobs that run for a target branch")
    pl.add_argument("--target", required=True, help="pull request target branch")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        print(" ".join(jobs_for(a.target)))
        return 0
    ensure_pilot()
    if a.cmd == "verify":
        return run_steps(verify_steps())
    env = {**os.environ, "SPECFLOW_TRUST_REF": resolve_base(a.base)}
    return run_steps(gate_steps(), env)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
