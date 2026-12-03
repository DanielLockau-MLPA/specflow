# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Install the agent instructions (AGENTS.md and a SKILL.md) into a workspace from tools/templates/agent-instructions.md.

  uv run python tools/install_agent_docs.py [WORKSPACE] [--force]     (WORKSPACE defaults to SPECFLOW_ROOT)

Writes WORKSPACE/AGENTS.md and WORKSPACE/.github/skills/specflow/SKILL.md with the tool checkout and workspace paths filled
in. Existing files are never overwritten without --force; setup.sh calls this with --install-agent-docs WORKSPACE.
"""
import argparse
import os
import sys
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = CODE_ROOT / "tools/templates/agent-instructions.md"
SKILL_HEADER = """---
name: specflow
description: "Work in a specflow project (needs, SysML v2 model, Gherkin spec, gates G1-G4): Q&A, drafting through the MCP servers, validation, traceability and what the agent must never do. Use when editing model/, specs/ or decisions/, or when the user mentions gates, approvals, requirements, SysML or scenarios."
---

"""


def render(tools, root):
    cmd = f"uv run --project {tools} python {tools}/tools/specflow.py"
    text = TEMPLATE.read_text(encoding="utf-8")
    text = "".join(line for line in text.splitlines(keepends=True) if "SPDX-" not in line).lstrip("\n")  # the project owns its copy
    return text.replace("{{CMD}}", cmd).replace("{{TOOLS}}", str(tools)).replace("{{ROOT}}", str(root))


def install(root, tools=CODE_ROOT, force=False):
    """Write the files; return (written, skipped) lists of paths."""
    root = Path(root).resolve()
    body = render(tools, root)
    targets = {root / "AGENTS.md": body, root / ".github/skills/specflow/SKILL.md": SKILL_HEADER + body}
    written, skipped = [], []
    for path, text in targets.items():
        if path.exists() and not force:
            skipped.append(path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("workspace", nargs="?", help="project repository (default: SPECFLOW_ROOT)")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    a = ap.parse_args(argv)
    root = a.workspace or os.environ.get("SPECFLOW_ROOT")
    if not root:
        print("give a workspace or set SPECFLOW_ROOT", file=sys.stderr)
        return 2
    written, skipped = install(root, force=a.force)
    for p in written:
        print(f"wrote {p}")
    for p in skipped:
        print(f"kept existing {p} (use --force to overwrite)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
