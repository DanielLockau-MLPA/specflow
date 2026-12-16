<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# SysON review round trip

SysON is an optional graphical SysML v2 modeller for reviewers who do not work with text. The `.sysml` files in git stay the
source of truth; SysON is a view, and changes made there return only as proposals.

Start it with `docker compose -f tools/syson/docker-compose.yml up -d` and open <http://localhost:8080>. The compose file pins the
image `v2026.9.5`.

## Commands

Settings: `SPECFLOW_SYSON_URL` (default `http://localhost:8080`), `SPECFLOW_SYSON_PROJECT` (default `specflow-model`).

| Command | Effect |
|---|---|
| `specflow syson check` | tests the API capabilities of the running server (SysON has no version endpoint) |
| `specflow syson push [--replace] [--no-views]` | uploads `model/*.sysml` into a new project and creates the default views; an existing project is replaced (its views are lost) only with `--replace` |
| `specflow syson pull [--out DIR]` | downloads the project as SysML text into `.specflow/syson/` (never into a gated path); the generated views file is skipped |
| `specflow syson normalize FILE... [--out DIR]` | folds SysON's export of `then action X;` (`then X;` plus a separate `action X;`) back and converts tabs |
| `specflow syson diff PULLED_DIR [--json]` | normalises a downloaded directory and reports per file the element IDs and action names added or removed against `model/`, changed `doc` texts (whitespace and quotes ignored) and a unified diff; exit status 1 when anything differs |

`normalize` and `diff` only report; `--out` refuses `model/`, `specs/`, `approvals/` and `decisions/`. Pulled text is untrusted
input and reaches the model only through a `model-mcp` proposal.

## Default views

SysON does not create diagrams from uploaded `view` statements, so `push` creates them through its GraphQL API. A view is skipped
when one of its parts has no elements, so a partial model pushes fine.

| View | Content |
|---|---|
| `stakeholderSourceNeedsDiagram` | stakeholders, requirement sources and needs with their links |
| `needsTable` | requirements table of the needs package |
| `useCaseCoverageDiagram` | use cases and the needs they cover |
| `needsToSystemRequirementsDiagram` | needs and the system requirements deriving from them |
| `systemRequirementsTable` | requirements table of the system requirements |
| `systemToDesignRequirementsDiagram` | system and design requirements |
| `designRequirementsTable` | requirements table of the design requirements |

Diagrams expose their elements one by one so the trace edges are drawn; tables expose their package recursively.
