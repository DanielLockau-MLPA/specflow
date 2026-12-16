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
    ap = argparse.ArgumentParser(description="Human actions on gates (signed with your own SSH key; agents never use this).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="per-gate and per-role verification, problems and drift; exit 1 if a gate is not open")
    sub.add_parser("roles", help="list the role names (kebab-case) and the principals that hold them")
    b = sub.add_parser("approve", help="sign an approval tag approval/<gate>/<role>.<n> on HEAD")
    b.add_argument("gate", help="G1..G4")
    b.add_argument("--role", required=True, help="role name as listed by `roles`")
    b.add_argument("-m", "--message", required=True, help="reason, stored in the tag message")
    b.add_argument("--commit", help="commit to sign (default HEAD); may be earlier than HEAD; the gate stays closed at HEAD if the scope changed since")
    w = sub.add_parser("waive", help="sign a time-limited waiver tag waiver/<rule>/<element>")
    w.add_argument("rule", help="trace rule name, e.g. requirement-verified")
    w.add_argument("element", help="element ID the waiver applies to")
    w.add_argument("--rationale", required=True, help="why the gap is accepted")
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
