<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# specflow: from needs to verified implementation

## What is this project about?

specflow keeps AI-assisted development verifiable: every requirement is
traceable to an executable test. The requirements and test bodies are signed off
by humans.
The workflow starts from requirement sources that
describe stakeholder needs. It builds a requirement and conceptual architecture
model of the system to be developed and verifies the development through
an executable specification that maps to those requirements.

```
requirement sources  →  system model  →  executable specification  →  implementation gate
```

The project borrows concepts and the modeling language (SysML v2) from MBSE but
does not aim at MBSE-compliant modeling. Its goal is verifiable
quality, mostly but not only for software, so it is closer to quality management.

## Motivation

### Problem statement

Communication with agentic AI is in many parts similar to communication with
human co-workers. We can arbitrarily phrase our wishes, use conversation to
achieve a common level of understanding and then some communication partners
implement something according to their understanding.
This works to a degree, but it causes problems with how well understanding is
shared and how ideas are prioritised.
These issues are nothing new
as they appear as well among groups of humans. There are concepts for improving
stability, consistency and verification which already exist and are waiting to be
adopted in AI workflows. Some of them, which historically came with a high
overhead, like requirements management at system and design level as well as
traceability, may now be affordable even for small projects that a single
developer builds in a few days.

### Approach

Planning documents and specification-driven approaches are common starting
points for AI work (see the [tooling comparison](docs/tooling-comparison.md)
for related tools). Specifications are a very developer-centered perspective
and already assume a lot about a system to be built. They are very useful for
the process but, in my view,
not a suitable starting point for work because they do not have a central focus
on answering why a project is shaped in a certain way. For me, hierarchical
requirements management is an appropriate tool to achieve this. At the highest
level, it focuses on who needs what, where the "who" can be any entity, not just
humans, usually referred to as a stakeholder. It then adds corresponding
requirements and constraints to a system to be built and only then moves to more
design related questions. Requirements are conventionally short single-purpose
statements which can easily be accepted or rejected. They are also identified by
IDs and linked to other requirement layers. I find three requirement layers
appropriate: needs, system requirements and design requirements.

As a useful extension to requirements, a conceptual architecture and use case models
can be added and linked to the requirements. Use cases connect stakeholder
interactions with the system for fulfilling their needs. The conceptual architecture
is valuable for connected workstreams like threat modeling and as a starting point
for human or AI technical insight into the system.

On the other side of the implementation, whatever it is built from, stands
acceptance testing. I chose executable specifications for this and added
traceability to the requirements.

Executable specifications still have a major gap: They test what is specified
only but do not cover any functionality that is not part of the specification.
Both AI agents and developers have the tendency to add surplus functionality
to projects, e.g., for testing purposes.
I therefore decided to add an optional railguard functionality which traces
functions executed during specification execution and compares the list with
functions defined in the project codebase. Through this, it finds code that no
specified behaviour exercises.
Functions that are not executed in a specification run have to be registered
in an allowlist which is maintained as a part of the specification to open the
implementation gate. Staying on function granularity makes the complexity of
this task manageable.

Traceability from requirement management to tests is already part of the concept
and is an important element of quality management. Another idea that I
decided to pull in from quality management is approval, basically a sign-off on
certain levels of the overall model and specification body to control what can
be changed when. Signing off creates commitment. The approvals must come from
a human. Changes on any level are possible at all times but higher levels will
have a higher potential impact on review & re-approval.

### Opinion on drawbacks and benefits

The criticism that this is not lightweight is justified.
The point is that AI assistance still makes the modeling process feel
lightweight enough because output can be created easily and the hierarchical
structure makes review work well-scoped. Still, human review is a major
bottleneck in this workflow. It also is dependent on consistency of requirements
data to the actually developed system and thus needs commitment in use.

Hierarchical requirements management, in agile and waterfall projects alike,
makes the project's complexity visible and removes the false hope that anything
can be changed at any time. Changes to basic assumptions or scope become very
costly once a project has grown.
Waterfall projects are not very prone to this particular caveat but tend to
over-engineer a project model and lose touch with reality.
Agile approaches are not meant to be used without modeling and planning,
but, at least in my experience, frequently start on a
gut-feeling basis and then are in danger of not catching up on requirements
management.
It is not certain whether the approach that I am experimenting with here
will be beneficial in addressing these issues. So far, it seems to work well
when applied to itself and one other (non-public) project.

Personally, I am much more on the side of short-lived experiments with tested
outcome when it comes to specific design & technical choices, but doing
requirements management narrows the options and challenges development.
Also, a requirement model communicates well what a system should look
like in the current iteration.
This can be important in handing over work to a colleague or another AI
agent instance. It also facilitates presenting a solution to a set of
stakeholders with diverse backgrounds.

## How specflow works

The following sections describe how the ideas above are put into practice.
Details are in the [workflow](docs/workflow.md) and
[architecture](docs/architecture.md) documentation, the full list of guides
is in the [documentation index](docs/index.md).

### Stages and gates

Work moves through four stages: needs, model, specification and
implementation. An AI agent interviews the humans (Q&A), drafts the content of
the next stage and runs the checks. The humans decide, review and approve. The
agent never approves, never writes to approved content and never holds
approval keys.

Every stage ends in a gate (G1 needs, G2 model, G3 specification, G4
implementation release). A gate is not a flag. It is computed from the
signed approvals of all required roles, the completeness of the trace and,
for G4, a recorded specification run in which every scenario passed. If the
optional railguard is enabled, G4 also requires that no function of the
implementation went unexecuted.

### Source of truth and traceability

The model (`.sysml`) and the specification (`.feature`) are plain text in
git and are reviewed as diffs. Diagrams and SysON are views on that text.

The trace runs from the requirement source to the need, the use case, the
system requirement (`SR-`) and the design requirement (`DR-`) down to the
design element and the scenario tag (`@SR-004`). A gap blocks a gate unless
a human waives it with a signed, time-limited waiver.

### Agent access

Agents change model and specification through proposals made via the MCP
(Model Context Protocol) servers `model-mcp` and `spec-mcp`. These confine
paths, filter confidential content and require a human confirmation for every
change (signed in out-of-band mode). Edits made by other means are detected
and keep the gates closed.

Once set up, the `specflow` CLI gives the same results locally and in CI,
without agent or network.

The workflow is not limited to software projects. This repository applies it
to itself: `model/` and `specs/` describe this toolchain.

## Quick reference: using specflow in your project

Prerequisites: git, [uv](https://docs.astral.sh/uv/), Python ≥ 3.14,
Node ≥ 20. Optional: JDK ≥ 17 (OMG Pilot validation), Docker (SysON).

```bash
git clone <this repository> ~/tools/specflow && cd ~/tools/specflow
./setup.sh --install                  # check/install dependencies
uv run python tools/pilot.py install  # reference SysML v2 validator (JDK 17+)
export SPECFLOW_ROOT=~/work/my-project  # your project repository
./setup.sh --install-agent-docs "$SPECFLOW_ROOT"  # AGENTS.md and skill
```

`./setup.sh` without options only reports what is missing.

Create the project layout (`model/`, `specs/`, `approvals/`) as described in
[new-project](docs/new-project.md), then register the MCP servers in your
client ([agent-and-mcp](docs/agent-and-mcp.md)). Copilot CLI needs the
out-of-band confirmation shell `uv run python tools/confirm_oob.py` in a
second terminal.

Everyday commands (`uv run python tools/specflow.py …`):

| Command | Purpose |
|---|---|
| `validate [--pilot]` | model syntax and references |
| `trace --stage needs\|model\|spec` | trace completeness |
| `context SR-004`, `impact SR-004` | bounded slice around an element; what a change affects |
| `run` | run the specification, record the evidence (commit it for G4) |
| `gate G1..G4` | evaluate a gate; non-zero exit while closed |
| `coverage`, `audit G4 …` | coverage report; audit queries and evidence bundle |
| `approve`, `status`, `roles`, `waive` | human actions: signed approvals and waivers |
| `syson check\|push\|pull\|diff` | optional SysON review round trip ([syson](docs/syson.md)) |
| `ingest run\|inventory` | extract text from source documents |

`uv run python tools/specflow.py` without arguments lists everything. In CI
use `uv run python tools/ci.py verify` ([ci](docs/ci.md)).

## Repository layout

| Path | Content |
|---|---|
| `model/` | SysML v2 model: needs, sources, use cases, system and design requirements, architecture |
| `specs/` | Gherkin scenarios tagged with model IDs, step bindings, railguard allowlist |
| `approvals/` | gate definitions, roles and approver public keys (trust anchor, hidden from agents) |
| `decisions/` | append-only decision logs |
| `tools/` | the toolchain: `specflow` CLI, validation, trace, gates, approvals, MCP servers, CI entry point |
| `docs/` | guides and generated diagrams; HTML build: `uv run --group docs sphinx-build -b html docs docs/_build/html` |
| `tests/` | tests of the tooling (`uv run pytest tests`, `uv run ruff check .`) |

## Conventions

- IDs are SysML short names (`SRC-`, `STK-`, `N-`, `UC-`, `SR-`, `DR-`) and
  are never reused.
- Agents propose changes on `proposal/*` branches. AI-assisted commits carry
  a `Co-authored-by` trailer.
- Generated files (`docs/diagrams*`, `AGENTS.md`, the skill) are not edited
  by hand.
- Releases: tag `vMAJOR.MINOR.PATCH` and update
  [CHANGELOG.md](CHANGELOG.md) and `version` in `pyproject.toml` together.

## License

MIT, see [LICENSE](LICENSE). Copyright (C) 2026 ML!PA Consulting GmbH.
Files carry `SPDX-FileCopyrightText` and `SPDX-License-Identifier` tags in a
comment header. Files that cannot (JSON, SVG, Mermaid sources, the lock file,
generated documents and the append-only decision logs) are covered by
`REUSE.toml`. New files need the same header.
