# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Normalise SysML text exported by SysON to the repository form, and report how it differs from `model/` (WR-022).

  uv run python tools/specflow.py syson normalize FILE... [--out DIR]
  uv run python tools/specflow.py syson diff PULLED_DIR [--root WORKSPACE] [--json]

SysON writes a canonical form: `then action X;` comes back as `then X;` plus a separate `action X;` (or `action X { ... }`)
in the same block, and indentation may use tabs. `normalize` restores the shorthand. `diff` normalises each pulled file,
compares it with the file of the same name in `model/` and lists the elements and action names that were added or removed
and a unified diff. Nothing is written into the workspace: `--out` refuses a directory inside the workspace's gated paths.
Changes that should reach the model go through a `model-mcp` proposal, which the human confirms.
"""
import argparse
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)

THEN_REF = re.compile(r"^( *)then (\w+);$")
SPECIAL = {"start", "done", "terminate"}
ELEMENT_ID = re.compile(r"<'([A-Z]{1,3}-\d+)'>")
ACTION_NAME = re.compile(r"\baction\s+(\w+)")
DOC_TEXT = re.compile(r"\bdoc\s*/\*(.*?)\*/", re.DOTALL)
GATED = ("model", "specs", "approvals", "decisions")


def block_end(lines, start):
    """Index of the line that closes the block opened on `start`, or `start` when it closes on the same line."""
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth <= 0:
            return i
    raise ValueError(f"unbalanced braces from line {start + 1}")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _definition(lines, i, name, n):
    """(first, last) of the `action name` definition at indent `n` in the block that contains line `i`, or None."""
    pattern = re.compile(rf"^ {{{n}}}action {re.escape(name)}(;| \{{.*)$")
    for rng in (range(i - 1, -1, -1), range(i + 1, len(lines))):
        for j in rng:
            if lines[j].strip() and _indent(lines[j]) < n:
                break
            if pattern.match(lines[j]):
                return j, block_end(lines, j)
    return None


def normalize_text(text):
    """The text with SysON's `then X;` plus `action X ...` pairs folded back to `then action X ...` (idempotent)."""
    text = "\n".join(re.sub(r"^\t+", lambda m: "    " * len(m.group(0)), row) for row in text.split("\n"))
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = THEN_REF.match(lines[i])
        found = _definition(lines, i, m.group(2), len(m.group(1))) if m and m.group(2) not in SPECIAL else None
        if not found:
            i += 1
            continue
        first, last = found
        body = lines[first:last + 1]
        body[0] = f"{m.group(1)}then {body[0].lstrip()}"
        if first > i:
            lines = lines[:i] + body + lines[i + 1:first] + lines[last + 1:]
            i += len(body)
        else:
            lines = lines[:first] + lines[last + 1:i] + body + lines[i + 1:]
            i = i - (last - first + 1) + len(body)
    return "\n".join(lines)


def facts(text):
    """Element IDs, action names and doc texts (whitespace collapsed, quotes dropped as SysON does) of a model text, as counts."""
    docs = [" ".join(d.replace("'", "").split()) for d in DOC_TEXT.findall(text)]
    return Counter([("id", e) for e in ELEMENT_ID.findall(text)] + [("action", a) for a in ACTION_NAME.findall(text)]
                   + [("doc", d) for d in docs])


def _label(kind, value):
    return f"{kind} {value}" if kind != "doc" else f"doc /* {value[:70]}{'...' if len(value) > 70 else ''} */"


def compare(pulled_text, current_text):
    """Report of the normalised pulled text against the workspace text of the same file."""
    normalized = normalize_text(pulled_text)
    mine, theirs = facts(current_text), facts(normalized)
    diff = list(difflib.unified_diff(current_text.splitlines(), normalized.splitlines(), "model", "pulled", lineterm="", n=1))
    added, removed = sorted(_label(*f) for f in (theirs - mine)), sorted(_label(*f) for f in (mine - theirs))
    return {"identical": not diff, "facts_equal": not added and not removed, "added": added, "removed": removed, "diff": diff}


def diff_report(pulled_dir, root):
    """{file name: compare report} for every .sysml file in `pulled_dir`; files without a counterpart are reported as new."""
    report = {}
    for f in sorted(Path(pulled_dir).glob("*.sysml")):
        current = Path(root) / "model" / f.name
        pulled = f.read_text(encoding="utf-8")
        if current.exists():
            report[f.name] = compare(pulled, current.read_text(encoding="utf-8"))
        else:
            report[f.name] = {"identical": False, "facts_equal": False, "new_file": True,
                              "added": sorted(_label(*f) for f in facts(normalize_text(pulled))), "removed": [], "diff": []}
    return report


def _check_out(out, root):
    target, base = Path(out).resolve(), Path(root).resolve()
    if any(target == base / g or (base / g) in target.parents for g in GATED):
        raise SystemExit(f"refusing to write into a gated path ({out}); use a scratch directory and a model-mcp proposal")


def _round_trip(args):
    import syson_client as client
    base, name = client.settings()
    try:
        if args.command == "check":
            results = client.check(base)
            for level, msg in results:
                print(f"{level.upper():5} {msg}")
            return 1 if any(level == "fail" for level, _ in results) else 0
        if args.command == "push":
            reports, diagrams = client.push(args.root, base, name, args.replace, not args.no_views)
            for file, report in reports.items():
                print(f"uploaded {file}" + (f" ({len(report.splitlines())} conversion notes)" if report.strip() else ""))
            for diagram in diagrams:
                print(f"created diagram {diagram}")
            return 0
        out = Path(args.root) / args.out if not Path(args.out).is_absolute() else Path(args.out)
        _check_out(out, args.root)
        written = client.pull(base, name, out)
        print(f"pulled {len(written)} files into {out}; compare with: specflow syson diff {out}")
        return 0
    except client.SysonError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 2


def main(argv):
    parser = argparse.ArgumentParser(prog="syson", description="Round trip with a SysON server (SPECFLOW_SYSON_URL, SPECFLOW_SYSON_PROJECT); see docs/syson.md.")
    sub = parser.add_subparsers(dest="command", required=True)
    norm = sub.add_parser("normalize", help="fold SysON export patterns back into the repository style; reports only")
    norm.add_argument("files", nargs="+")
    norm.add_argument("--out", help="write the normalised files here (default: print to stdout)")
    norm.add_argument("--root", default=".")
    diff = sub.add_parser("diff", help="compare a pulled directory with model/ (element IDs, actions, docs); exit 1 on differences")
    diff.add_argument("pulled_dir")
    diff.add_argument("--root", default=".")
    diff.add_argument("--json", action="store_true")
    sub.add_parser("check", help="test the API capabilities of the running SysON server")
    pushp = sub.add_parser("push", help="upload model/*.sysml into a new SysON project and create the default views")
    pushp.add_argument("--replace", action="store_true", help="replace an existing project (its views are lost)")
    pushp.add_argument("--no-views", action="store_true", help="do not generate the default diagrams")
    pushp.add_argument("--root", default=".")
    pullp = sub.add_parser("pull", help="download the project as SysML text (never into a gated path)")
    pullp.add_argument("--out", default=".specflow/syson", help="target directory")
    pullp.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    if args.command in ("check", "push", "pull"):
        return _round_trip(args)
    if args.command == "normalize":
        if args.out:
            _check_out(args.out, args.root)
            Path(args.out).mkdir(parents=True, exist_ok=True)
        for name in args.files:
            text = normalize_text(Path(name).read_text(encoding="utf-8"))
            if args.out:
                (Path(args.out) / Path(name).name).write_text(text, encoding="utf-8")
                print(f"wrote {Path(args.out) / Path(name).name}")
            else:
                print(text)
        return 0
    report = diff_report(args.pulled_dir, args.root)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for name, r in report.items():
            print(f"{name}: " + ("identical" if r["identical"] else "new file" if r.get("new_file") else
                                 "same elements, actions and docs (formatting differs)" if r["facts_equal"] else "differs"))
            for key in ("added", "removed"):
                for item in r[key]:
                    print(f"  {key}: {item}")
            for line in r["diff"][:60]:
                print(f"    {line}")
    return 0 if all(r["facts_equal"] for r in report.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
