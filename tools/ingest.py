# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Extract text from source documents and inventory which documents the model cites (WR-009).

  ingest.py run [--src docs/sources] [--force]   extract text/tables into .specflow/ingest/ (git-ignored) + manifest.json
  ingest.py inventory [--src docs/sources]       list which SRC items cite which documents, and which documents no SRC cites

Extractors: .md/.txt (copied), .pdf (pypdf), .docx (python-docx), .xlsx (openpyxl). Install the libraries with
`uv sync --group ingest` (or `uv run --group ingest ...`). Other files (images, ...) are listed as `unsupported`
so a human knows they were not read. Extracted text is untrusted data, like every input document.
The manifest records path, SHA-256, status and the output file; unchanged files are skipped.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)
from arch import block, data_root, read_model

HINT = "install with: uv sync --group ingest"


def _pdf(path):
    from pypdf import PdfReader
    return "\n\n".join(f"--- page {i} ---\n{p.extract_text() or ''}" for i, p in enumerate(PdfReader(path).pages, 1))


def _docx(path):
    from docx import Document
    d = Document(str(path))
    out = [p.text for p in d.paragraphs]
    for n, t in enumerate(d.tables, 1):
        out.append(f"--- table {n} ---")
        out += ["\t".join(c.text.strip() for c in r.cells) for r in t.rows]
    return "\n".join(out)


def _xlsx(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"--- sheet {ws.title} ---")
        out += ["\t".join("" if c is None else str(c) for c in row) for row in ws.iter_rows(values_only=True)]
    return "\n".join(out)


def _plain(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


EXTRACTORS = {".md": _plain, ".txt": _plain, ".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _out_dir(ws_root):
    return ws_root / ".specflow/ingest"


def run(src="docs/sources", force=False, ws_root=None):
    root = Path(ws_root) if ws_root else data_root()
    out = _out_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    mf = out / "manifest.json"
    old = {e["path"]: e for e in json.loads(mf.read_text(encoding="utf-8"))["files"]} if mf.exists() else {}
    files = []
    for f in sorted(p for p in (root / src).rglob("*") if p.is_file()):
        rel = f.relative_to(root).as_posix()
        digest = _sha(f)
        prev = old.get(rel)
        if prev and prev["sha256"] == digest and prev["status"] == "ok" and not force:
            files.append({**prev, "cached": True})
            continue
        entry = {"path": rel, "sha256": digest, "status": "ok", "output": None, "chars": 0}
        extract = EXTRACTORS.get(f.suffix.lower())
        if extract is None:
            entry["status"] = "unsupported"
        else:
            try:
                text = extract(f)
                target = out / "text" / (rel + ".txt")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                entry.update(output=target.relative_to(root).as_posix(), chars=len(text))
                if not text.strip():
                    entry["status"] = "empty"
            except ImportError as e:
                entry["status"] = f"missing-dependency: {e.name} ({HINT})"
            except Exception as e:  # noqa: BLE001  (any extractor failure is recorded per file, not fatal)
                entry["status"] = f"failed: {type(e).__name__}: {e}"[:300]
        files.append(entry)
    mf.write_text(json.dumps({"files": files}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return files


def inventory(src="docs/sources", ws_root=None):
    """{"cited": {path: [SRC ids]}, "uncited": [paths], "missing": {SRC id: path}, "external": [SRC ids without a file reference]}."""
    root = Path(ws_root) if ws_root else data_root()
    refs = {}
    for text in read_model(root).values():
        for m in re.finditer(r"item\s+<'(SRC-\d+)'>\s+\w+", text):
            ref = re.search(r':>>\s*reference\s*=\s*"([^"]*)"', block(text, m.end()))
            refs[m.group(1)] = ref.group(1) if ref else ""
    files = {p.relative_to(root).as_posix() for p in (root / src).rglob("*") if p.is_file()}
    cited, missing, external = {}, {}, []
    for sid, ref in sorted(refs.items()):
        if ref in files:
            cited.setdefault(ref, []).append(sid)
        elif "/" in ref and ref.split("/")[0] in {"docs", "inputs", "sources"} or ref.startswith(src):
            missing[sid] = ref
        else:
            external.append(sid)
    return {"cited": cited, "uncited": sorted(files - set(cited)), "missing": missing, "external": external}


def main(argv):
    cmd = argv[0] if argv else ""
    src = argv[argv.index("--src") + 1] if "--src" in argv else "docs/sources"
    if cmd == "run":
        files = run(src, "--force" in argv)
        for e in files:
            print(f"{e['status'].split(':')[0]:18} {e['path']}" + (f" -> {e['output']}" if e["output"] else ""))
        return 1 if any(e["status"] not in ("ok",) for e in files) else 0
    if cmd == "inventory":
        inv = inventory(src)
        for path, ids in inv["cited"].items():
            print(f"CITED     {path}  by {', '.join(ids)}")
        for path in inv["uncited"]:
            print(f"UNCITED   {path}")
        for sid, ref in inv["missing"].items():
            print(f"MISSING   {sid} cites {ref}, which does not exist")
        for sid in inv["external"]:
            print(f"EXTERNAL  {sid} (no file reference, e.g. a norm)")
        return 1 if inv["uncited"] or inv["missing"] else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
