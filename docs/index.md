<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# Documentation index

Hand-written guides:

| Guide | Content |
|---|---|
| [workflow.md](workflow.md) | End-to-end workflow, stages, gates, roles, commands |
| [new-project.md](new-project.md) | Applying the framework to a new project; reusable and project-specific parts |
| [traceability.md](traceability.md) | ID scheme, link vocabulary, trace rules, queries |
| [gates-and-approvals.md](gates-and-approvals.md) | Signed approvals, gate evaluation, revisions, audit |
| [agent-and-mcp.md](agent-and-mcp.md) | MCP servers, tools, prompts, guards |
| [ci.md](ci.md) | GitHub merge gate: `tools/ci.py`, workflow, rulesets, trust anchor |
| [../CHANGELOG.md](../CHANGELOG.md) | Release history; update it on every version bump |
| [waivers.md](waivers.md) | Accepting a trace gap with a signed, time-limited waiver |
| [third-party-skills.md](third-party-skills.md) | Registering, reviewing and pinning third-party skills; review workbooks |
| [retrospective.md](retrospective.md) | Findings from dogfooding the workflow |
| [tooling-comparison.md](tooling-comparison.md) | Feature comparison with existing tools (build versus reuse, DL-025) |

Generated files (do not edit by hand): [diagrams.md](diagrams.md) and `diagrams/` (from `tools/arch.py`), [step_vocabulary.md](step_vocabulary.md) (from `tools/steps_vocab.py`).
`sources/` holds input documents of this project.
