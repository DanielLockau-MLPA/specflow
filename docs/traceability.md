<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# Traceability
Traceability connects requirement sources to executable evidence. It is computed from the model text and the feature
files; nothing is stored separately.

## Chain

```
Source (SRC) ── cites ──▶ Need (N) ◀── covers ── Use case (UC) ── exercises ──▶ L1 requirement (SR)
                                                                  SR ── derives ──▶ N
L2 requirement (DR) ── derives ──▶ SR        DR ◀── satisfy ── design element (part)
Scenario ── tag @SR-nnn @DR-nnn ──▶ requirement it verifies
Source ── raisedBy ──▶ Stakeholder (STK)
```

Tracing happens **as high as possible**: needs cite sources directly; use cases, SRs and DRs inherit their sources by
following `covers`, `derives` and `cites` links. A requirement may have several sources.

## IDs

| Prefix | Element | Defined in |
|---|---|---|
| `STK-nnn` | stakeholder | `model/00_needs.sysml` |
| `N-nnn` | need | `model/00_needs.sysml` |
| `SRC-nnn` | requirement source | `model/05_sources.sysml` |
| `UC-nn` | use case | `model/10_use_cases.sysml` |
| `SR-nnn` | system (L1) requirement | `model/20_system_requirements.sysml` |
| `DR-nnn` | design (L2) requirement | `model/30_design_requirements.sysml` |

IDs are SysML short names (`<'SR-004'>`), never reused and never renumbered. `uv run python tools/specflow.py id check SR-100` tells whether a new ID is acceptable (right format, unused). Deleted IDs stay retired.

## Link statements

Links use standard SysML v2 relations. The name of each link carries the relation, so the trace service reads `(label, from, to)`:

```sysml
// derives: standard derivation connection (import RequirementDerivation::*); original = the higher level, derive = the lower level
#derivation connection 'DR-012 derives SR-008' { end #original ::> ApprovalGates; end #derive ::> ApprovalRecord; }
// covers, exercises, cites, raisedBy: dependencies annotated with the metadata of package TraceMetadata (model/01_trace_metadata.sysml)
#Covers dependency 'UC-01 covers N-001' from UseCaseName to NeedName;
```

Verbs: `cites`, `raisedBy`, `covers`, `exercises`, `derives`. Allocation uses SysML `satisfy <requirement> by <part path>;`.

**Standard SysML v2 or specflow extension.** Standard: packages, `requirement def`/`requirement`, `doc`, short names, `satisfy`, `use case`, actions, `#derivation connection`, `dependency`, `metadata def`. Specflow extensions: the `kind` and `status` attributes of requirements, `RequirementSource` items, the `TraceMetadata` definitions and the meaning of the link verbs, the `@SR-`/`@DR-` scenario tags.

**Notation history.** Until 1.2.x links were plain `dependency 'label' from A to B;` statements. The tools read both notations in 1.3.x; the plain notation is removed in 2.0.0. `uv run python tools/migrate_links.py [--root DIR] (--out DIR | --in-place)` converts a model and aborts if the set of links would change; it is repeatable. Model changes are gated, so apply the result to a proposal branch and re-approve.

**Validation.** The default validator (`sysml-v2-lsp`) is lenient. The OMG Pilot Implementation (the reference implementation) also rejects dangling references and missing imports; install it with `uv run python tools/pilot.py install` (pinned release, SHA-256 checked, needs a JDK >= 17) and use `specflow validate --pilot` or `SPECFLOW_VALIDATOR=pilot`. CI always uses it; a gate with `"pilot": true` in `approvals/gates.json` stays closed when the Pilot is missing or reports errors.

## Rules

Violations are reported per stage by `uv run python tools/specflow.py trace --stage <stage>`.

| Stage | Rule | Violation when |
|---|---|---|
| needs | `need-covered` | no use case covers the need |
| needs | `need-sourced` | a need cites no source |
| needs | `source-stakeholder` | a source names no stakeholder |
| needs | `source-cited` | no need cites a source |
| model | `usecase-exercises` | a use case exercises no requirement |
| model | `l1-derives-need` | an SR derives from no need |
| model | `l2-derives-l1` | a DR derives from no SR |
| model | `l2-allocated` | a DR is satisfied by no design element |
| model | `source-traceable` | a UC, SR or DR reaches no source through covers/derives/cites |
| model | `link-target-exists` | a link names an unknown ID |
| spec | `scenario-tagged` | a scenario has no ID tag |
| spec | `tag-valid` | a tag names an unknown ID |
| spec | `requirement-verified` | an SR or DR has no scenario |
| model | `scope-valid`, `scope-decision` | `scopeStatus` is not `in`/`deferred`/`out`, or a deferred/out element cites no existing DL entry |
| refs | `link-dangling`, `link-stale` | a link target is missing, or changed since the gate approval (not part of `all`) |

A gate evaluates the stages in its configuration. A violation can be waived by a human with a signed, time-limited waiver ([waivers](waivers.md)); it then stays visible in reports.

## Scope status

An element in phased scope declares it inside its declaration:

```sysml
requirement <'N-012'> LongRangeRadio : Need {
    attribute scopeStatus = "deferred";   // in (default) | deferred | out
    attribute scopeDecision = "DL-019";   // the decision log entry that decided it
    doc /* ... */
}
```

Deferred and out-of-scope elements are excluded from the coverage and trace rules, and are listed in the output (`SCOPE ...` lines, `scoped_out` in JSON and in the gate report), so the exclusion stays visible. Their deciding DL entry must exist. Use a [waiver](waivers.md) instead when an element stays in scope but a gap is accepted for a limited time.

## Queries and reports

- `uv run python tools/specflow.py coverage --format markdown` shows per level how many elements are covered, plus scenario counts.
- `uv run python tools/specflow.py impact SR-004` lists upstream and downstream elements, scenarios and gates whose approvals would become stale.
- The MCP tool `trace(element_id)` (model server) answers "what does this element trace to?" in both directions, and prefix targets work (`DR-002` → `SRC`, `SRC-002` → `STK`).
- `uv run python tools/arch.py orphans` (MCP `orphans`) lists elements that have no trace link at all.
- `docs/diagrams.md` contains generated views of the chain (need → UC, need → L1, UC → L1, L1 → L2, allocation, and `09_full_trace` with every link).
