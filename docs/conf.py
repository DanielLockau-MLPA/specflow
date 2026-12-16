# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT
"""Sphinx configuration of the HTML documentation.

Build: uv run --group docs sphinx-build -b html docs docs/_build/html
"""

project = "specflow"
author = "ML!PA Consulting GmbH"
copyright = "2026 ML!PA Consulting GmbH"

extensions = ["myst_parser", "sphinxcontrib.mermaid"]
myst_fence_as_directive = ["mermaid"]
myst_heading_anchors = 3
suppress_warnings = ["misc.highlighting_failure"]

exclude_patterns = ["_build", "sources", "examples", "diagrams/*.mmd"]
html_theme = "furo"
html_title = "specflow"
