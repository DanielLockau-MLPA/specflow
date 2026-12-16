# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Verify the signed human confirmations stored with decision log entries (WR-011, DR-044).

  uv run python tools/decision_signatures.py verify [--json]

Entries before the first signed entry are legacy; every later entry needs a valid signature of a registered key. Exit code 1
when an entry is unsigned or invalid.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import specflow_core as core


def main(argv):
    parser = argparse.ArgumentParser(prog="decisions", description="Verify the signed confirmations of decision-log entries.")
    parser.add_argument("command", choices=["verify"])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = core.verify_decisions()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report["entries"]:
            print(f"{row['status']:8} {row['id']} ({row['stage']}) {row['detail']}")
        print(f"decisions: {report['signed']} signed, {report['legacy']} legacy, {len(report['problems'])} problem(s)")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
