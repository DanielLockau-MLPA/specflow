# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gate
import specflow_core as core


def sh(cwd, *a):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True)


def test_only_scenario_tags_name_elements_in_non_model_files(tmp_path):
    sh(tmp_path, "git", "init", "-q", "-b", "main")
    sh(tmp_path, "git", "config", "user.email", "t@example.com")
    sh(tmp_path, "git", "config", "user.name", "t")
    (tmp_path / "specs/features").mkdir(parents=True)
    (tmp_path / "specs/steps").mkdir()
    (tmp_path / "specs/features/a.feature").write_text("Feature: a\n")
    (tmp_path / "specs/steps/a.py").write_text("x = 1\n")
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-q", "-m", "init")
    (tmp_path / "specs/features/a.feature").write_text(
        'Feature: a\n  @SR-040 @DR-021\n  Scenario: s\n    Given the element "SR-900" is added\n')
    (tmp_path / "specs/steps/a.py").write_text('x = "SR-777"\n')
    sh(tmp_path, "git", "add", "-A")
    sh(tmp_path, "git", "commit", "-q", "-m", "change")
    sha = core.git("rev-parse", "HEAD", cwd=tmp_path)
    assert gate._changed_elements(core.Workspace(tmp_path), sha, ["specs/"]) == ["DR-021", "SR-040"]
