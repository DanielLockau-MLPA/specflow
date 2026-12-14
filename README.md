<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# System model to executable specification

> [!NOTE]
> Although a few concepts and the chosen modeling language have been inspired by MBSE (model based system engineering),
> this work does not attempt to represent an MBSE-compliant workflow.

Tooling for a human-gated, AI-assisted workflow:
needs → SysML v2 model → executable specification → implementation gate, with traceability throughout.
The repository dogfoods itself: `model/` and `specs/` describe this toolchain. Current version: see [CHANGELOG.md](CHANGELOG.md).
Documentation: [docs/index.md](docs/index.md).

## License

MIT, see [LICENSE](LICENSE). Copyright (C) 2026 ML!PA Consulting GmbH. Files carry `SPDX-FileCopyrightText` and
`SPDX-License-Identifier` tags in a comment header; files that cannot (JSON, SVG, Mermaid sources, the lock file, generated
documents and the append-only decision logs) are covered by `REUSE.toml`. New files need the same header.

## Layout

| Path | Content |
|---|---|
| `model/` | SysML v2 text model: needs, sources, use cases, L1 system requirements, L2 design requirements, architecture |
| `specs/features/` | Gherkin scenarios tagged with model IDs (`@SR-004 @DR-002`) |
| `specs/steps/`, `specs/environment.py` | Step bindings that exercise the real tooling in throwaway git workspaces |
| `specs/railguard_allowlist.json`, `specs/railguard.json` | Railguard exceptions with reasons; optional external providers (gated) |
| `approvals/` | Gate definitions, roles and approver public keys (the trust anchor; hidden from agents) |
| `decisions/` | Append-only decision logs (`model.md`, `spec.md`) |
| `tools/` | The toolchain: `specflow` CLI, validation, trace, gates, approvals, railguard, MCP servers, CI entry point, setup helpers |
| `docs/` | Guides ([index](docs/index.md)), generated diagrams and step vocabulary |
| `tests/` | Tests of the tooling |
| `.github/` | CI workflow, CODEOWNERS and the Copilot CLI MCP configuration |
| `.specflow/results/last_run.json` | Recorded spec run, the G4 evidence (committed) |

Trace chain: Need → Use case → L1 requirement (`SR-`) → L2 requirement (`DR-`) → design element (`satisfy`) → scenario (tag).
Trace links in the model use standard SysML v2 relations: `derives` is a `#derivation connection`, `covers`, `exercises`, `cites` and `raisedBy` are `#Verb dependency` statements annotated with `TraceMetadata`. See [traceability](docs/traceability.md). The model is validated with the OMG Pilot Implementation (`uv run python tools/pilot.py install`, then `specflow validate --pilot`; needs a JDK >= 17); CI requires it.

## Setup

```bash
./setup.sh              # check and list dependencies (changes nothing)
./setup.sh --install    # install Python (uv) and Node packages, plus the headless browser for diagrams
```

Further options: `--syson` (pull the SysON images), `--install-system` (apt packages for git, node, java; asks for sudo),
`--yes` (no prompts). Required: git, uv, Python ≥ 3.14, Node ≥ 20. Optional: Java ≥ 17, Docker.

## Daily commands

```bash
uv run python tools/validate_model.py          # syntax and semantic check of model/*.sysml (non-zero exit on errors)
uv run python tools/arch.py check              # architecture consistency: ports, connections, allocation of all DRs
uv run python tools/arch.py diagrams --render  # regenerate docs/diagrams/*.mmd, .svg, .png and docs/diagrams.md
uv run python tools/tracecheck.py check             # trace completeness: needs, model and spec stages (--stage, --json)
uv run python tools/coverage_report.py                # coverage report per level and gate (--format json|markdown, --out FILE)
uv run behave specs/features --dry-run         # parse the specs and bind steps
uv run behave specs/features                   # run all scenarios against the real tooling (~1 min)
uv run python tools/specflow.py run            # run the specs and record .specflow/results/last_run.json (G4 evidence; commit it)
uv run python tools/specflow.py gate G4        # evaluate a gate: approvals, trace stages, spec run, railguard, unreviewed AI commits
uv run python tools/specflow.py impact SR-004  # upstream/downstream elements, scenarios and gates needing re-approval
uv run python tools/specflow.py audit G4 approvals|waivers|changes|test-evidence|integrity|bundle
uv run python tools/ci.py verify               # what CI runs for every pull request (ruff, pytest, validate, trace, fresh spec run)
uv run python tools/ci.py gates --base origin/main   # G1-G4 with the trust anchor read from the base revision
uv run python tools/specflow.py ingest run     # extract text from docs/sources (needs: uv sync --group ingest)
uv run python tools/steps_vocab.py             # regenerate docs/step_vocabulary.md
uv run pytest tests                            # tests of the tooling
uv run ruff check .                            # coding conventions and basic static analysis (default linter; --fix for safe fixes)
```

Validator warnings about unsatisfied or unverified requirements are expected for needs and L1 requirements,
because only L2 requirements are allocated to design elements.

## Viewing the diagrams

Open `docs/diagrams.md` (embeds pre-rendered SVGs). Sources are `docs/diagrams/*.mmd` (Mermaid); to render them yourself
paste one into <https://mermaid.live>, use a VS Code Mermaid extension, or run
`tools/node/node_modules/.bin/mmdc -p tools/node/puppeteer.json -i docs/diagrams/00_overview_layers.mmd -o out.svg`.
Arrows point from the sender of a request to its receiver.

## Waivers

Trace gaps are waived by a signed tag `waiver/<rule>/<element>[.n]` whose message has the lines `rationale:` and `expiry: YYYY-MM-DD`.
It counts only with a verified signer who is a registered non-agent principal, a rationale and a future expiry; newer
revisions supersede older ones. Create one with `uv run python tools/approve.py waive ...`. Details: [docs/waivers.md](docs/waivers.md).

## Sources

Requirement sources (`SRC-nnn`: norms, written communication, other documents) are in `model/05_sources.sysml`, each raised by a stakeholder (`STK-nnn`, in `model/00_needs.sysml`). Needs `cite` sources; UC/SR/DR reach sources through the trace chain (`tracecheck.py` rules `need-sourced`, `source-stakeholder`, `source-cited`, `source-traceable`). `docs/sources/project-brief.md` is the summarized original brief.

## Optional: SysON (graphical model review)

Using SysOn can be useful as an interaction point for people which are not focused on text-based modeling.

To run SysOn via docker, execute `docker compose -f tools/syson/docker-compose.yml up -d`, then open <http://localhost:8080>.

The `.sysml` files in git remain the source of truth.

SysON exports a step written as `then action X;` as `then X;` plus a separate `action X;`. `specflow syson normalize FILE... [--out DIR]` folds that back and converts tabs; `specflow syson diff PULLED_DIR [--json]` normalises the files of a downloaded directory and reports, per file, the element IDs and action names that were added or removed against `model/` together with a unified diff (exit status 1 when anything differs). Both commands only report: `--out` refuses `model/`, `specs/`, `approvals/` and `decisions/`, and a change reaches the model through a `model-mcp` proposal. The report also lists changed, added and removed `doc` texts (whitespace and quotes ignored).

Round trip with a running SysON (`SPECFLOW_SYSON_URL`, default `http://localhost:8080`; `SPECFLOW_SYSON_PROJECT`, default `specflow-model`): `specflow syson check` tests the API capabilities (SysON has no version endpoint; the compose file pins the image `v2026.9.5`), `specflow syson push [--replace]` uploads `model/*.sysml` into a new project, adds a generated default view set (stakeholder/source/need connectivity, use case coverage, need→system and system→design requirement traceability, and a requirements table per level) and creates one diagram or table per view (`--no-views` skips this; SysON does not create diagrams from uploaded `view` statements) (an existing project is only replaced with `--replace`; its views are lost), and `specflow syson pull [--out DIR]` downloads the project as SysML text into `.specflow/syson/` (never into a gated path). Then run `specflow syson diff .specflow/syson`; pulled text is untrusted input and reaches the model only through a `model-mcp` proposal.

## Conventions

- IDs are SysML short names: `SRC-` requirement source, `STK-` stakeholder, `N-` need, `UC-` use case, `SR-` L1 requirement, `DR-` L2 requirement.
  They must never be reused.
- Agents propose changes on `proposal/*` branches only; commits made with AI assistance carry a `Co-authored-by` trailer.
- Generated files (`docs/diagrams*`, `docs/step_vocabulary.md`) are not edited by hand.
- Releases: tag `vMAJOR.MINOR.PATCH` and update [CHANGELOG.md](CHANGELOG.md) and `version` in `pyproject.toml` together (see the top of the changelog).

## MCP servers (stdio)

- `model-mcp` (`tools/mcp_model.py`): `list_elements`, `read_element`, `search`, `trace`, `orphans`, `validate`, `render`, `request_model_draft`, `edit_element`.
- `spec-mcp` (`tools/mcp_spec.py`): `list_specs`, `draft_scenarios`, `run`, `coverage`.
- Both: `read_document` (content labelled untrusted), `list_decisions`, `get_decision`, `record_decision`, `propose_edit`, `propose_patch`, `approval_status`, and the prompts `model-qa`, `spec-qa`, `review`.

Register them in any MCP client as stdio commands, with `SPECFLOW_ROOT` pointing at the workspace. Guards:
paths are confined to the workspace (`.git` and `approvals/` are protected), edits go only to `proposal/*` branches and
never to files in the scope of a gate that has approval tags (unless the operator unlocks the branch), and `record_decision`, `propose_edit` and `propose_patch` need a human
confirmation, either through the client's elicitation prompt or, for clients that cannot elicit such as Copilot CLI, out-of-band in a
second terminal with a signed answer (`tools/confirm_oob.py`). Decisions are appended to `decisions/<stage>.md`.
Registration, tool details and confirmation modes: [docs/agent-and-mcp.md](docs/agent-and-mcp.md). To give an agent its entry point in a project, run
`./setup.sh --install-agent-docs <workspace>` (writes `AGENTS.md` and a `SKILL.md`).

## Approvals and gates

Gates are opened by stakeholders, not by one owner. Each required role signs its own tag `approval/<gate>/<role>.<n>` (n = revision; `approve` creates the next one, the newest valid revision counts, older ones stay as history; an unversioned tag is revision 0)
with an SSH key whose public half is in `approvals/keys/<principal>.pub`. Protected configuration (agents cannot read
or write `approvals/`):

- `approvals/gates.json`: per gate (G1 needs, G2 model, G3 specs, G4 implementation release: also requires a fresh spec run in which every scenario passed, except `@manual` ones that the approvers attest, and the railguard check) the scope paths and required roles; `allow_single_person`
  permits one person to hold all roles (prototype only; status reports `single_person`).
- `approvals/roles.json`: principal (key file name) to roles.

A gate is open only if every role has a valid tag from a principal holding that role, all tags cover the same scope
content, all are on the same commit, and the scope has not changed since. If an approver signs a later commit, a new revision starts and the others must re-sign; `approve --commit <sha>` signs an earlier commit (a stable baseline) even if the scope changed since; the gate then stays closed on the newer content until it is approved there. There is no separate "gate open" tag; the state is derived.

- `uv run python tools/approve.py roles` lists the exact role names (kebab-case, e.g. `requirements-owner`, not the model's `RequirementsOwner`) and who holds them.
- `uv run python tools/approve.py approve G2 --role reviewer -m "reason"` signs on HEAD with your own key (needs
  `git config gpg.format ssh` and `user.signingkey`; scope changes must be committed first).
- `uv run python tools/approve.py status` shows per-role verification, problems and drift (exit 1 if any gate is not open).

Tags are mutable locally. On a self-hosted git server install `tools/hooks/pre-receive` (with `SPECFLOW_KEYS_DIR`) so that only validly signed `approval/*` and `waiver/*` tags can be created and none can be moved or deleted; on GitHub use a tag ruleset instead ([docs/ci.md](docs/ci.md)).

Agents only have the read-only `approval_status` tool. Files in an approved scope cannot be changed by the agent's edit tools.

## Railguard

At G4, functions of the implementation that no scenario executed keep the gate closed unless `specs/railguard_allowlist.json` lists them with a reason; an allowlisted function that a scenario did execute is an error. The function inventory and the trace come from providers: built-in for Python, configurable commands in `specs/railguard.json` for other languages and targets. See [docs/gates-and-approvals.md](docs/gates-and-approvals.md#railguard-functions-no-scenario-executed-g4).

## Continuous integration

`tools/ci.py` is the single entry point of the GitHub workflow: job `verify` for every pull request, job `gates` (G1 to G4, trust anchor read from the base commit) for pull requests into `main`. Only merge commits are used. Setup of the rulesets and CODEOWNERS: [docs/ci.md](docs/ci.md).

## Step bindings

`specs/environment.py` and `specs/steps/world.py` give every scenario a throwaway git workspace with test keys (alice holds all roles,
bob only `reviewer`, agent-1 none, mallory is unregistered). Steps live in `specs/steps/<letter>_*.py`. The SysON scenario is `@manual`.

## Known gaps

The pre-receive hook does not check the signer's role (the gate evaluation does), only `read_document` applies the confidentiality filter, SysON import is manual, and the SysML v2 trace links and requirement kinds are project conventions that are not yet standard relations (WR-003). See `docs/retrospective.md` for the findings of the first iterations.
