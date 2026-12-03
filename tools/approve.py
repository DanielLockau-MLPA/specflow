# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Human CLI for gate approvals. Not exposed through MCP.

  uv run python tools/approve.py roles
  uv run python tools/approve.py status
  uv run python tools/approve.py approve G2 --role reviewer -m "Reviewed model, no findings"
  uv run python tools/approve.py waive need-covered N-003 --rationale "Covered in iteration 3" --expiry 2027-03-31

Each stakeholder runs `approve` for their own role with their own SSH key (git config gpg.format ssh,
user.signingkey). A gate opens when all required roles have signed the same commit (one gate revision) and its scope
has not changed since. If the repository moved on without touching the scope, an approver can join the existing
revision with `--commit <sha>`; signing a later commit starts a new revision that all roles must sign again.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import approvals
import specflow_core as core


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("roles")
    b = sub.add_parser("approve")
    b.add_argument("gate")
    b.add_argument("--role", required=True)
    b.add_argument("-m", "--message", required=True)
    b.add_argument("--commit", help="commit to sign (default HEAD); may be earlier than HEAD; the gate stays closed at HEAD if the scope changed since")
    w = sub.add_parser("waive")
    w.add_argument("rule")
    w.add_argument("element")
    w.add_argument("--rationale", required=True)
    w.add_argument("--expiry", required=True, help="YYYY-MM-DD")
    a = ap.parse_args()
    print(core.root_notice(), file=sys.stderr)
    if a.cmd == "waive":
        import waivers
        try:
            name, v = waivers.create_waiver(a.rule, a.element, a.rationale, a.expiry)
        except core.Rejected as e:
            print(e, file=sys.stderr)
            return 1
        print(f"{name} signed by {v.signer}")
        return 0
    if a.cmd == "roles":
        ws = core.Workspace()
        roles_of = json.loads((ws.root / "approvals/roles.json").read_text(encoding="utf-8"))
        for gate, g in approvals.gates(ws).items():
            print(f"{gate}: scope {', '.join(g['scope'])}")
            for r in g["roles"]:
                holders = ", ".join(p for p, rs in roles_of.items() if r in rs) or "(nobody)"
                print(f"  {r}  <- {holders}")
        return 0
    if a.cmd == "status":
        st = approvals.status()
        print(json.dumps(st, indent=2))
        return 0 if all(g["open"] for g in st.values()) else 1
    try:
        v = approvals.create_approval(a.gate, a.role, a.message, commit=a.commit)
    except core.Rejected as e:
        print(e, file=sys.stderr)
        return 1
    print(f"approval for {a.gate}/{a.role} signed by {v.signer} (older revisions are superseded, not deleted)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
