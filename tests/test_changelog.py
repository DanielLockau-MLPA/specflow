# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_changelog_has_an_entry_for_the_project_version():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    headings = re.findall(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    assert version in headings, f"CHANGELOG.md has no '## [{version}]' heading"
