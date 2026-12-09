# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Migrate use cases to the pattern without `perform` statements (WR-016, DR-045).

  uv run python tools/migrate_use_cases.py [--root WORKSPACE] [--map UC-01.altRejected=approveBaseline ...]
                                           [--out DIR | --in-place]

Before:
    subject system : ProjectSystem { perform main.recordDecisions; }
    actor ai : AiAgent { perform main.askQuestions; perform altUntrustedInput; }
    action main { action supplyInputs; then action askQuestions; }
    action altRejected { doc /* From askQuestions: ... */ }
After:
    actor ai : AiAgent { doc /* Performs: askQuestions, altUntrustedInput. */ }
    action main { action supplyInputs; then action askQuestions { action altRejected { ... } } }

`perform` creates an unnamed usage per statement in a viewer, and no tool reads it. The performer is named in the doc of the
subject or actor instead. An alternative flow moves below the main-flow step it branches from: the step named after `From ` in
its doc, or the one given with --map. Alternatives without a known step stay where they are and are listed. The migration
checks that the use case IDs and all action names stay the same and that no `perform` is left. Without --out or --in-place
nothing is written.

With --performers the `Performs:` lines are converted into a named reference inside each step (WR-019), which a viewer shows
on the action node and which creates no unnamed element:
    actor ai : AiAgent;
    action askQuestions { ref part performer_ai :> ai; }
Text that went through SysON (`then X;` plus `action X;`) is normalised first (see syson_normalize.py).
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)
from syson_normalize import block_end as _block_end
from syson_normalize import normalize_text

USE_CASE = re.compile(r"^( *)use case\s+<'([A-Z]{1,3}-\d+)'>[^{;]*\{$", re.MULTILINE)
PERFORM_LINE = re.compile(r"^( *)((?:subject|actor)\b[^{]*)\{\s*((?:perform\s+[\w.:]+\s*;\s*)+)\}$")
ACTION_NAME = re.compile(r"\baction\s+(\w+)")
STEP = re.compile(r"^( *)(then )?action (\w+);$")
ALT_START = re.compile(r"^( *)action (alt\w*) \{(.*)$")
FROM = re.compile(r"\bFrom (\w+)")
PERFORMER_OWNER = re.compile(r"^( *)(?:subject|actor)\s+(\w+)\b[^{;]*\{$")
PERFORMS_DOC = re.compile(r"^\s*doc /\* Performs: (.+)\. \*/$")
ACTION_LINE = re.compile(r"^( *)(then )?action (\w+)(?:(;)| \{(.*))$")


def _performers(line):
    m = PERFORM_LINE.match(line)
    names = [p.split(".")[-1] for p in re.findall(r"perform\s+([\w.:]+)\s*;", m.group(3))]
    indent = m.group(1)
    return [f"{indent}{m.group(2).rstrip()} {{", f"{indent}    doc /* Performs: {', '.join(names)}. */", f"{indent}}}"]


def _refs(body, uc, left):
    """Convert the `Performs:` docs of the subject and actors into a named reference in each performed action."""
    performers, rest, i = {}, [], 0
    while i < len(body):
        m = PERFORMER_OWNER.match(body[i])
        doc = PERFORMS_DOC.match(body[i + 1]) if m and i + 2 < len(body) else None
        if doc and body[i + 2].strip() == "}":
            for name in (n.strip() for n in doc.group(1).split(",")):
                performers.setdefault(name, []).append(m.group(2))
            rest.append(body[i].rstrip()[:-1].rstrip() + ";")
            i += 3
        else:
            rest.append(body[i])
            i += 1
    out, used = [], set()
    for row in rest:
        m = ACTION_LINE.match(row)
        if not m or m.group(3) not in performers:
            out.append(row)
            continue
        used.add(m.group(3))
        pad = m.group(1)
        refs = [f"{pad}    ref part performer_{a} :> {a};" for a in performers[m.group(3)]]
        out.append(f"{pad}{m.group(2) or ''}action {m.group(3)} {{")
        out += refs
        inner = (m.group(5) or "").strip()
        if m.group(4):
            out.append(f"{pad}}}")
        elif inner.endswith("}") and inner.count("{") + 1 == inner.count("}"):
            out += [f"{pad}    {inner[:-1].strip()}", f"{pad}}}"] if inner[:-1].strip() else [f"{pad}}}"]
        elif inner:
            out.append(f"{pad}    {inner}")
    left += [f"{uc}.{n} (performer of an unknown action)" for n in performers if n not in used]
    return out


def _nest(lines, uc, mapping, left):
    """Move alternative flows of one use case below their main-flow step."""
    main = next((i for i, row in enumerate(lines) if re.match(r"^ *action main \{$", row)), None)
    if main is None:
        return lines
    main_end = _block_end(lines, main)
    steps = {m.group(3): i for i in range(main + 1, main_end) if (m := STEP.match(lines[i]))}
    alts, i = [], 0
    while i < len(lines):
        m = ALT_START.match(lines[i])
        if m and not main <= i <= main_end:
            end = _block_end(lines, i)
            first = i
            while first > 0 and lines[first - 1].strip().startswith("//"):
                first -= 1
            alts.append((m.group(2), first, end))
            i = end
        i += 1
    moves = {}
    for name, first, end in alts:
        text = " ".join(lines[first:end + 1])
        found = mapping.get(f"{uc}.{name}") or (FROM.search(text).group(1) if FROM.search(text) else None)
        if found in steps:
            moves.setdefault(steps[found], []).append((first, end))
        else:
            left.append(f"{uc}.{name}")
    drop = {n for spans in moves.values() for a, b in spans for n in range(a, b + 1)}
    out = []
    for n, row in enumerate(lines):
        if n in drop:
            continue
        m = STEP.match(row)
        if n in moves and m:
            out.append(f"{m.group(1)}{m.group(2) or ''}action {m.group(3)} {{")
            for a, b in moves[n]:
                out += [f"{'    ' * 2}{r}" if r.strip() else r for r in lines[a:b + 1]]
            out.append(f"{m.group(1)}}}")
        else:
            out.append(row)
    return out


def migrate_text(text, mapping=None, left=None, performers=False):
    """The migrated text; `left` collects the alternatives that could not be nested (idempotent). With `performers` the
    `Performs:` docs become named references inside the performed actions."""
    mapping = mapping or {}
    left = left if left is not None else []
    lines = normalize_text(text).split("\n")
    out, i = [], 0
    while i < len(lines):
        m = USE_CASE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        end = _block_end(lines, i)
        body = []
        for row in lines[i + 1:end]:
            body += _performers(row) if PERFORM_LINE.match(row) else [row]
        body = _nest(body, m.group(2), mapping, left)
        if performers:
            body = _refs(body, m.group(2), left)
        out += [lines[i]] + body + [lines[end]]
        i = end + 1
    return "\n".join(out)


def facts(texts):
    uc = re.compile(r"use case\s+<'([A-Z]{1,3}-\d+)'")
    return Counter([("uc", u) for t in texts for u in uc.findall(t)] + [("action", a) for t in texts for a in ACTION_NAME.findall(t)])


def migrate(root, mapping=None, left=None, performers=False):
    """Migrate every model file of a workspace; returns {relative path: new text} for the files that change."""
    files = {p: p.read_text(encoding="utf-8") for p in sorted((Path(root) / "model").glob("*.sysml"))}
    new = {p: migrate_text(t, mapping, left, performers) for p, t in files.items()}
    if facts(files.values()) != facts(new.values()):
        raise SystemExit("migration aborted: use case IDs or action names changed")
    for p, t in new.items():
        for m in USE_CASE.finditer(t):
            if re.search(r"\bperform\b", t[m.end():t.index("\n    }\n", m.end())]):
                raise SystemExit(f"migration aborted: a perform statement is left in {p.name} ({m.group(2)})")
    return {p.relative_to(root).as_posix(): t for p, t in new.items() if t != files[p]}


def main(argv):
    p = argparse.ArgumentParser(prog="migrate_use_cases")
    p.add_argument("--root", default=".", help="workspace (default: current directory)")
    p.add_argument("--map", action="append", default=[], metavar="UC-01.altX=step",
                   help="branching step of an alternative flow whose doc names none")
    p.add_argument("--performers", action="store_true",
                   help="convert the `Performs:` docs into a named reference inside each performed action (WR-019)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--out", help="write the changed files below this directory")
    g.add_argument("--in-place", action="store_true")
    a = p.parse_args(argv)
    left = []
    changed = migrate(a.root, dict(x.split("=", 1) for x in a.map), left, a.performers)
    for name in changed:
        print(("write " if a.out or a.in_place else "would write ") + name)
        if a.out or a.in_place:
            target = Path(a.out or a.root) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(changed[name], encoding="utf-8")
    for alt in left:
        what = "performer without a matching action" if "(performer" in alt else "not nested (no branching step known; use --map)"
        print(f"{what}: {alt.replace(' (performer of an unknown action)', '')}")
    if not changed:
        print("nothing to migrate")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
