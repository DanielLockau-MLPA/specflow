# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

"""Parser backend for the OMG SysML v2 Pilot Implementation (the reference implementation, DR-041).

  uv run python tools/pilot.py install     download the pinned kernel release into tools/pilot/kernel (needs network)
  uv run python tools/pilot.py status      installed? java available?
  SPECFLOW_VALIDATOR=pilot uv run python tools/validate_model.py     (or: validate_model.py --pilot)

The Pilot resolves references across files and checks the standard library imports, which the default
sysml-v2-lsp backend does not. All model files are validated as one unit; findings are mapped back to file and line.
Needs a JDK (the validator is a single Java source file, tools/pilot/Validate.java) and the downloaded kernel.
"""
import hashlib
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import exectrace  # noqa: F401  (starts the railguard function trace when SPECFLOW_TRACE_DIR is set)

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "tools/pilot/kernel"
VALIDATOR = ROOT / "tools/pilot/Validate.java"
RELEASE = "2026-09.1"
VERSION = "0.63.1"
URL = f"https://github.com/Systems-Modeling/SysML-v2-Pilot-Implementation/releases/download/{RELEASE}/jupyter-sysml-kernel-{VERSION}.zip"
SHA256 = "2ab938037b8d3a02a3518019b6e81b356a994f4a5214727bfedcfd64bad25415"
TIMEOUT = 600


def jar():
    return KERNEL / f"jupyter-sysml-kernel-{VERSION}-all.jar"


def installed():
    return jar().exists() and (KERNEL / "sysml.library").is_dir()


def install():
    """Download the kernel release, verify its SHA-256 and unpack the jar and the standard library."""
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "kernel.zip"
        urllib.request.urlretrieve(URL, archive)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != SHA256:
            raise RuntimeError(f"checksum mismatch for {URL}: {digest}")
        KERNEL.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            for member in z.namelist():
                if member.startswith("sysml/") and not member.endswith("/") and not member.endswith("kernel.json"):
                    target = KERNEL / member[len("sysml/"):]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(member))


def combine(docs):
    """One text from all files (sorted by path) plus the line ranges to map findings back: [(first_line, path, lines)]."""
    parts, ranges, line = [], [], 1
    for path in sorted(docs):
        text = docs[path] if docs[path].endswith("\n") else docs[path] + "\n"
        n = text.count("\n")
        parts.append(text)
        ranges.append((line, path, n))
        line += n
    return "".join(parts), ranges


def parse_output(stdout, ranges):
    """Findings from the '@@SEVERITY<TAB>LINE<TAB>MESSAGE' lines of Validate.java."""
    findings = []
    for row in stdout.splitlines():
        if not row.startswith("@@"):
            continue
        severity, _, rest = row[2:].partition("\t")
        line_text, _, message = rest.partition("\t")
        line = int(line_text) if line_text.isdigit() else 1
        path, local = ranges[0][1], line
        for first, p, n in ranges:
            if first <= line < first + max(n, 1):
                path, local = p, line - first + 1
        sev = {"ERROR": "error", "WARNING": "warning"}.get(severity, "info")
        findings.append({"file": path, "line": local, "column": 1, "severity": sev, "code": "pilot", "message": message})
    return findings


def run(text):
    """Run the Pilot on a text and return its stdout (needs the kernel and a JDK)."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "model.sysml"
        src.write_text(text, encoding="utf-8")
        cmd = ["java", "-cp", str(jar()), str(VALIDATOR), str(KERNEL / "sysml.library"), str(src)]
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, check=False)
        except FileNotFoundError as e:
            raise RuntimeError("java not found: the Pilot validator needs a JDK >= 17 (javac)") from e
    if "@@" not in done.stdout and done.returncode:
        raise RuntimeError(f"Pilot validator failed ({done.returncode}): {done.stderr.strip()[-400:]}")
    return done.stdout


def backend(docs):
    """Parser backend (SPECFLOW_PARSER_BACKEND=pilot:backend): validate all files as one unit."""
    if not installed():
        raise RuntimeError("the OMG Pilot Implementation is not installed; run: uv run python tools/pilot.py install")
    text, ranges = combine(docs)
    return parse_output(run(text), ranges)


def main(argv):
    if argv[:1] == ["install"]:
        install()
        print(f"installed Pilot {VERSION} ({RELEASE}) in {KERNEL}")
        return 0
    if argv[:1] == ["status"]:
        print(f"pilot kernel: {'installed' if installed() else 'not installed'} ({KERNEL})")
        return 0 if installed() else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
