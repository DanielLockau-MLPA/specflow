<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# Changelog

All notable changes are listed here, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions are git tags `vMAJOR.MINOR.PATCH` and match `version` in `pyproject.toml`.

**On every version bump:** move the entries of *Unreleased* under a new `## [x.y.z] - date` heading, set `version` in
`pyproject.toml` (then `uv lock`), tag `vx.y.z` after the gates are signed, and add the compare link at the end of this file.
`tests/test_changelog.py` fails if the version in `pyproject.toml` has no heading here.

## [Unreleased]

### Added
- HTML documentation site: `uv run --group docs sphinx-build -b html docs docs/_build/html` (Sphinx, MyST, Furo; `docs` dependency group).
- `docs/architecture.md` (components, guards, railguard mechanism, threat summary) and `docs/syson.md` (SysON round trip and default views).

### Changed
- README rewritten: idea, concepts and a quick reference for using specflow in a project; details moved to `docs/`.
- User guides refer to the architecture page instead of describing guards and the railguard mechanism.
- `--help` of `specflow`, `approve`, `ci`, `syson`, `confirm_oob`, `tracecheck`, `context`, `decisions`, `impact`, `specrun`, `validate_model` and `arch` is complete (`specrun --help` no longer starts a spec run).

### Removed
- `docs/retrospective.md` (historical; findings resolved, recoverable from git history).
- `docs/step_vocabulary.md` and `tools/steps_vocab.py` (no process used the generated list; DL-033).
- `docs/third-party-skills.md` (not aligned with the project goals; DL-029 superseded by DL-032).

## [1.8.0] - 2026-12-14

### Added
- Design requirement DR-048 and two scenarios in feature 23 for the default views.
- `syson push` also generates a default view set from `model/` and creates one diagram or requirements table per view through SysON's GraphQL API: stakeholder/source/need connectivity, use case coverage of needs, need→system and system→design requirement traceability, and a table per requirement level. Connectivity views expose the elements by ID (SysON draws an exposed package as one box and ignores `filter`); tables expose the package recursively (`::**`); `--no-views` skips it. SysON does not create diagrams from uploaded `view` statements, so the diagrams are created explicitly. The generated `specflow_views.sysml` is not part of `model/` and `syson pull` skips it (WR-021).

### Security
- Dependencies updated for known advisories: `dompurify`, `ws` and `katex` (via `mermaid` ^12.4.1) in `tools/node`, and `opentelemetry-api` 1.46.1 (transitive, via `mcp`). `npm audit` and `pip-audit` report nothing. All of these are development or diagram tooling; none processes untrusted network input in normal use.

### Changed
- Agent instructions (`AGENTS.md`, skill) define what counts as a decision (any choice between options, rejected or deferred scope, accepted limitation), require a decision with rationale and rejected alternatives alongside every proposal that changes `model/` or `specs/`, and ask the agent to compare the session's choices with the decision log before it summarises or hands over. The decision log stays limited to the model and spec stages.
- Agent instructions (`AGENTS.md`, skill) gain a "Tooling setup and diagnostics" section: Pilot status and install, `validate --pilot` as the authoritative check, `setup.sh` and `smoke.py`, how to read confirmation timeouts, and the other commands. The session checklist checks the Pilot first.

## [1.7.0] - 2026-12-14

### Added
- `specflow syson check|push|pull`: optional SysON round trip. `push` uploads `model/*.sysml` into a SysON project (created if absent; an existing one is replaced only with `--replace`), `pull` downloads the project as SysML text into `.specflow/syson/` (never into a gated path), `check` verifies the REST and GraphQL capabilities the round trip uses. Configured with `SPECFLOW_SYSON_URL` and `SPECFLOW_SYSON_PROJECT` (WR-020, WR-023, DR-047, feature 23).
- `syson diff` also compares the `doc` texts of elements (whitespace and quote characters ignored), so edits made in SysON become visible even when undo there is unreliable.
- `setup.sh` reports whether SysON answers (optional, WR-024).

### Changed
- The SysON compose file pins the image to `eclipsesyson/syson:v2026.9.5` instead of `latest`. SysON has no version endpoint, so `check` tests capabilities rather than the version.

## [1.6.0] - 2026-12-09

### Added
- `specflow syson normalize|diff`: normalises text exported from SysON (folds `then X;` plus a separate `action X;` back to `then action X;`, converts tabs) and reports added and removed element IDs and action names against `model/` with a unified diff. It refuses to write into gated paths (WR-022, DR-046).
- Validation warning `unknown-performer` for a performer reference that names neither the subject nor an actor of its use case (WR-019).

### Changed
- Use cases name the performer of a step with a named reference `ref part performer_<actor> :> <actor>;` inside the action, so viewers show performers on the action nodes without extra perform nodes (WR-019, DR-045). `migrate_use_cases.py --performers` converts the `Performs:` documentation form; the old forms stay accepted until the next major version. The migration also normalises SysON's split step notation.

## [1.5.0] - 2026-12-09

### Added
- `context(element_id, depth)` tool on both MCP servers and `specflow context` command: a bounded slice around an element (neighbours up to 3 links with relation and short text, tagged scenarios, naming decisions), capped with an explicit truncation flag and subject to the confidentiality filter (WR-025).
- Agent instructions: read the model through tools, start focused work from `context`, cite element IDs (WR-017).

## [1.4.1] - 2026-12-08

### Fixed
- Signed decision log entries stay valid when the signer's public key is removed or rotated (WR-018): `decisions verify` and the gate check the entry against the key registered when it was confirmed. An entry naming a fingerprint that was never registered is still invalid.

## [1.4.0] - 2026-12-08

### Changed
- The confidentiality filter now covers every tool that returns model, spec or decision content (`read_element`, `list_elements`,
  `search`, `render`, `list_specs`, `draft_scenarios`, decision tools), not only `read_document`.
- Proposal tools reject new IDs that are malformed or were used before on any branch (SR-022, DR-028).
- Every L1 requirement is now exercised by a use case; the architecture documents how the prototype realises the guard parts.

### Added
- `impact(element_id)` tool on both MCP servers (SR-010).
- WR-011: decision-log entries recorded with `SPECFLOW_CONFIRM_MODE=oob` carry the SSH-signed human confirmation
  (`confirmed-by`, `confirmed-key`, `confirmed-on`, `confirmation-id`, `confirmation-signature`). `specflow decisions verify
  [--json]` checks them; the optional gate setting `"decision_signatures": true` in `approvals/gates.json` fails a gate on
  unsigned or invalid entries after the first signed one (earlier entries are legacy). Elicit-mode confirmations yield unsigned
  entries. Removing or rotating a key in `approvals/keys/` invalidates the entries it signed.
- WR-016: use cases name their performers in the `doc` of the subject and actor usages instead of `perform` statements, and nest
  alternative flows in the main-flow step where they branch. `validate` warns (`unnamed-usage`) about `perform` statements in
  use cases; the old form is still accepted until the next major version. `tools/migrate_use_cases.py [--map UC-01.altX=step]
  [--out DIR | --in-place]` converts a model and aborts when use case IDs or action names would change. The agent instructions
  template describes the pattern.

## [1.3.2] - 2026-12-08

### Added
- `record_decision(..., branch?)` records a decision on an existing `proposal/*` branch (WR-012); decision IDs stay unique across branch and working tree.
- `list_proposals` and `read_proposal_diff(branch, file?)` MCP tools (WR-013).
- `trace(id, branch?)` and `validate(branch?, stage?)` evaluate a proposal branch; `propose_patch(..., stage?)` reports only trace violations the proposal introduces, split from pre-existing ones, with a stage default derived from the touched files (WR-013).
- Tracecheck rule `decision-affected-dangling`: a decision's `affected` IDs must exist in the model (WR-012).
- Confirmation shell heartbeat; an unanswered confirmation reports "confirmation channel not reachable" when no shell was running (WR-014).
- `docs/third-party-skills.md`: policy for third-party skills; workbook export deferred (WR-015).

### Fixed
- The gate's "unreviewed AI-authored content" report no longer lists IDs that only appear inside step code or scenario text; in feature files only the scenario tags count.

## [1.3.1] - 2026-12-04

### Changed
- update allowlist to open gate G4: two entries removed that are now covered

## [1.3.0] - 2026-12-04

### Added
- OMG Pilot Implementation as validation backend (DR-041, DR-042): `tools/pilot.py` (pinned, SHA-256-checked kernel download; needs a JDK), `specflow validate --pilot` or `SPECFLOW_VALIDATOR=pilot`. CI installs and uses it; gates with `"pilot": true` fail closed without it.
- `tools/migrate_links.py` converts a model to the standard trace notation and aborts if the set of links would change.
- `model/01_trace_metadata.sysml` (`TraceMetadata` annotations).

### Changed
- Trace links use standard SysML v2 relations (DR-043): `derives` as `#derivation connection`, `covers`, `exercises`, `cites` and `raisedBy` as annotated dependencies. The tools read both notations in this release; the plain `dependency` notation is removed in 2.0.0 (breaking). Labels and IDs are unchanged.
- Decisions DL-027 (deferred: `verification def`/`verify` modelling of scenarios) and DL-028.

### Notes
- Gated content changed (model, specs, allowlist): G1 to G4 need re-approval. Enable `"pilot": true` for G2 and G4 in `approvals/gates.json`.

## [1.2.1] - 2026-12-04

### Changed
- README and `docs/` aligned with the implementation (MCP tools, railguard rules, CI, repository layout).

### Added
- This changelog.

## [1.2.0] - 2026-12-04

### Added
- CI merge gate for GitHub (DR-039, DR-040, `docs/ci.md`): `tools/ci.py` with the jobs `verify` (ruff, pytest, model validation, trace check, fresh scenario run) and `gates` (G1 to G4, G4 with a spec run) for changes into `main`; thin workflow `.github/workflows/ci.yml` (`pull_request` only, read-only permissions, SHA-pinned actions); `.github/CODEOWNERS` for the trust anchor.
- Trust anchor from the base revision: with `SPECFLOW_TRUST_REF` set, `approvals/keys`, `roles.json` and `gates.json` are read from that revision, so a change under review cannot register its own key, role or weaker gate.
- Feature 14 (13 scenarios), including approvals that stay valid across a merge commit.
- Decision DL-026: pluggable railguard design.

### Notes
- The pipeline has not run on GitHub yet. Rulesets (merge method *Merge* only, required checks, protected `approval/*` and `waiver/*` tags) must be configured by hand, see `docs/ci.md`.
- Not included: diagram rendering and the Java cross-check in CI, an Azure DevOps pipeline.

## [1.1.0] - 2026-12-04

### Added
- Pluggable railguard providers (SR-018, DR-036, DR-038): the function inventory and the execution trace come from providers. The built-in Python providers are the default; other languages and targets configure argv commands in the gated `specs/railguard.json` (JSON with `schema`, `functions`, `complete`). Incomplete traces, such as sampled program-counter traces, are stored and reported. `tools/railguard.py`, `docs/examples/railguard/elf_provider.py` (nm-based example).
- Feature 13 (9 scenarios) and `tests/test_railguard_providers.py`.

## [1.0.0] - 2026-12-04

First tagged release: needs, SysML v2 model, Gherkin specification and implementation gate with signed approvals, MCP servers and the `specflow` CLI, all describing the toolchain itself.

### Added
- Gates G1 to G4 derived from SSH-signed approval tags, trace stages, a fresh spec run (G4) and unreviewed-AI-commit detection; waivers, audit queries, evidence bundle, impact analysis, pre-receive hook.
- Railguard (SR-018, DR-036, DR-037): functions that no scenario executed keep G4 closed unless allowlisted with a reason; an allowlisted function that a scenario executed is an error.
- MCP servers `model-mcp` and `spec-mcp` with workspace guard, input guard, confidentiality filter and human confirmation; `propose_patch` and `edit_element` for incremental edits, `get_decision` and idempotent `record_decision`, `orphans`, `approval_status`.
- Out-of-band confirmation with an interactive shell (`confirm_oob.py`).
- Source documents: `SRC-`/`STK-` model, `ingest` command, scope status (`in`, `deferred`, `out`).
- Agent instructions: `AGENTS.md` and `SKILL.md` installed by `setup.sh --install-agent-docs`; `smoke.py` setup check.
- Use in external workspaces through `SPECFLOW_ROOT`; MIT license with SPDX headers.

[Unreleased]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.8.0...HEAD
[1.8.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.4.1...v1.5.0
[1.4.1]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.3.2...v1.4.0
[1.3.2]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/DanielLockau-MLPA/specflow/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/DanielLockau-MLPA/specflow/releases/tag/v1.0.0
