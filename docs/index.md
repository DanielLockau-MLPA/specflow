<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# specflow documentation

specflow is a human-gated, AI-assisted workflow from needs through a SysML v2 model and an executable Gherkin specification
to an implementation gate, with traceability throughout. The guides describe how to use it; how it is built is described in
the [architecture](architecture.md).

```{toctree}
:caption: Using specflow
:maxdepth: 1

new-project
workflow
traceability
gates-and-approvals
agent-and-mcp
syson
waivers
ci
```

```{toctree}
:caption: Architecture and background
:maxdepth: 1

architecture
diagrams
tooling-comparison
```

```{toctree}
:caption: Project
:maxdepth: 1

changelog
```

| Guide | Content |
|---|---|
| [new-project.md](new-project.md) | Applying specflow to a new project |
| [workflow.md](workflow.md) | End-to-end workflow, stages, gates, roles, commands |
| [traceability.md](traceability.md) | ID scheme, link vocabulary, trace rules, queries |
| [gates-and-approvals.md](gates-and-approvals.md) | Signed approvals, gate evaluation, revisions, audit |
| [agent-and-mcp.md](agent-and-mcp.md) | Registering the MCP servers, tools, prompts, confirmation |
| [syson.md](syson.md) | Optional SysON review round trip and default views |
| [waivers.md](waivers.md) | Accepting a trace gap with a signed, time-limited waiver |
| [ci.md](ci.md) | GitHub merge gate: workflow, rulesets, trust anchor |
| [architecture.md](architecture.md) | Components, guards, railguard mechanism, threat summary |
| [diagrams.md](diagrams.md) | Generated architecture and trace diagrams (`tools/arch.py`, do not edit) |
| [tooling-comparison.md](tooling-comparison.md) | Feature comparison with existing tools (DL-025) |

HTML build: `uv run --group docs sphinx-build -b html docs docs/_build/html` (output in `docs/_build/`, git-ignored).
`sources/` holds the input documents of this project.
