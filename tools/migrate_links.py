# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Migrate trace links to the standard SysML v2 notation (WR-003, DR-042).

  uv run python tools/migrate_links.py [--root WORKSPACE] [--out DIR | --in-place]

Before (plain dependencies whose name carries the relation):
    dependency 'SR-013 derives N-005' from SpecTraceCompleteness to EndToEndTraceability;
    dependency 'UC-01 exercises SR-001' from ElicitRequirements to SystemRequirements::QAndABeforeDrafting;
After:
    #derivation connection 'SR-013 derives N-005' {
        end #original ::> EndToEndTraceability;
        end #derive ::> SpecTraceCompleteness;
    }
    #Exercises dependency 'UC-01 exercises SR-001' from ElicitRequirements to SystemRequirements::QAndABeforeDrafting;

`derives` becomes a standard derivation connection (library RequirementDerivation); the other verbs become dependencies
annotated with the metadata of the package TraceMetadata (model/01_trace_metadata.sysml, created when missing). The label
and the IDs stay, so the trace tools read both notations. The migration checks that the set of (label, from, to)
links is identical before and after and aborts otherwise. Without --out or --in-place nothing is written.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)
from arch import link_statements

METADATA_FILE = "model/01_trace_metadata.sysml"
VERBS = {"covers": "Covers", "exercises": "Exercises", "cites": "Cites", "raisedBy": "RaisedBy"}
METADATA_USE = re.compile(rf"#(?:{'|'.join(VERBS.values())}) dependency")
PLAIN = re.compile(r"^([ \t]*)dependency '([^']*)' from ([\w:]+) to ([\w:]+);(.*)$", re.MULTILINE)
PACKAGE = re.compile(r"^package \w+ \{\n(?:[ \t]+doc /\*.*?\*/\n)?", re.MULTILINE | re.DOTALL)

METADATA_TEXT = """// SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
// SPDX-License-Identifier: MIT

package TraceMetadata {
    doc /* Annotations that give the trace links their meaning. A link is a dependency whose name carries the
           relation ('UC-01 covers N-001'); the annotation makes the relation machine-readable for any SysML v2 tool.
           The relation derives is a standard derivation connection (RequirementDerivation) and needs no annotation. */

    metadata def Covers { :> annotatedElement : SysML::Dependency; doc /* A use case covers a need. */ }
    metadata def Exercises { :> annotatedElement : SysML::Dependency; doc /* A use case exercises a system requirement. */ }
    metadata def Cites { :> annotatedElement : SysML::Dependency; doc /* A need cites a requirement source. */ }
    metadata def RaisedBy { :> annotatedElement : SysML::Dependency; doc /* A requirement source was raised by a stakeholder. */ }
}
"""


def _statement(m):
    indent, label, a, b, rest = m.groups()
    verb = label.split()[1]
    if verb == "derives":
        return (f"{indent}#derivation connection '{label}' {{\n{indent}    end #original ::> {b};\n"
                f"{indent}    end #derive ::> {a};\n{indent}}}{rest}")
    if verb in VERBS:
        return f"{indent}#{VERBS[verb]} dependency '{label}' from {a} to {b};{rest}"
    return m.group(0)


def migrate_text(text):
    """The migrated text with the imports the new notation needs (idempotent)."""
    out = PLAIN.sub(_statement, text)
    wanted = []
    if "#derivation connection" in out:
        wanted.append("RequirementDerivation")
    if METADATA_USE.search(out):
        wanted.append("TraceMetadata")
    missing = [f"    private import {p}::*;\n" for p in wanted if f"import {p}::*" not in out]
    if missing and out != text:
        out = PACKAGE.sub(lambda m: m.group(0) + "".join(missing), out, count=1)
    return out


def link_counts(texts):
    return Counter(link for t in texts for link in link_statements(t))


def migrate(root, out=None):
    """Migrate every model file of a workspace; returns {relative path: new text} for the files that change."""
    files = {p: p.read_text(encoding="utf-8") for p in sorted((Path(root) / "model").glob("*.sysml"))}
    new = {p: migrate_text(t) for p, t in files.items()}
    if link_counts(files.values()) != link_counts(new.values()):
        raise SystemExit("migration aborted: the set of trace links changed")
    changed = {p.relative_to(root).as_posix(): t for p, t in new.items() if t != files[p]}
    meta = Path(root) / METADATA_FILE
    uses_metadata = any(METADATA_USE.search(t) for t in new.values())
    if uses_metadata and not meta.exists():
        changed[METADATA_FILE] = METADATA_TEXT
    return changed


def main(argv):
    p = argparse.ArgumentParser(prog="migrate_links")
    p.add_argument("--root", default=".", help="workspace (default: current directory)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--out", help="write the changed files below this directory")
    g.add_argument("--in-place", action="store_true")
    a = p.parse_args(argv)
    changed = migrate(a.root)
    for name in changed:
        print(("write " if a.out or a.in_place else "would write ") + name)
        if a.out or a.in_place:
            target = Path(a.out or a.root) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(changed[name], encoding="utf-8")
    if not changed:
        print("nothing to migrate")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
