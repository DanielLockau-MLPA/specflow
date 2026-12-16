<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# Architecture

How specflow is built and why it is safe to put an AI agent in front of it. The authoritative description is the
SysML v2 model in `model/40_architecture.sysml` (parts, ports, connections, allocation of every design requirement);
the diagrams are generated from it and are collected in [diagrams.md](diagrams.md). This page explains the parts in prose.
For how to use the tools, see the user guides listed in the [index](index.md).

## Boundary and components

Inside the boundary: the two MCP servers, the services behind them, the review/audit CLI, the confirmation channel and the
operator configuration. Outside: the MCP client and its LLM, the git host, SysON and the humans.

| Layer | Components |
|---|---|
| Agent-facing | `ModelMcpServer`, `SpecMcpServer`, `PromptLibrary`, behind `InputGuard` |
| Services | `TraceService`, `ImpactAnalyzer`, `SpecRunner`, `ExecutionTracer`, `IdRegistry`, `DecisionLogService`, `ViewExporter` |
| Governance (human only) | `ApprovalService`, `ApprovalTagStore`, `GateEvaluator`, `AuditReporter`, `RefGuardHook`, `ReviewCli`, `ConfirmationChannel` |
| Storage access | `WorkspaceGuard` (files), git (tags, branches, history) |

Start with "Overview by layer" on [diagrams.md](diagrams.md), then the views for the
agent path, services,
governance and storage. Arrows point from the sender of
a request to its receiver.

## Guards

None of the guards relies on the LLM following instructions.

| Guard | Effect |
|---|---|
| WorkspaceGuard | all paths are confined to the workspace; `.git` and `approvals/` are protected |
| ConfidentialityFilter | content from paths in `.specflow/exclusions.json` or with a marker (default `CONFIDENTIAL`) is withheld from the agent and the exclusion is logged. Applied by `read_document`, `read_element`, `list_elements`, `search`, `render`, `list_specs`, `draft_scenarios`, `read_proposal_diff` and the decision tools; excluded elements are omitted from lists and searches |
| IdRegistry | proposal tools reject a new short name that is malformed or was ever used on any branch, so concurrent proposals cannot hand out the same ID |
| InputGuard | all agent-facing traffic passes it; content is labelled untrusted; state-changing tools need a human confirmation |
| ConfirmationChannel | the human decision is requested outside the agent's control (client elicitation or the signed out-of-band answer); without a valid answer the call is refused |
| Approved scopes | `propose_edit` refuses files in the scope of a gate that has approval tags, unless the operator unlocked the branch |

The path of an agent request and the human confirmation is shown in
"Agent-facing path and human confirmation" on [diagrams.md](diagrams.md); usage is in [agent-and-mcp.md](agent-and-mcp.md).

## Approvals and gates

Approvals are signed git tags (`approval/<gate>/<role>.<n>`), verified against public keys in `approvals/keys/` that agents
cannot read or write. `ApprovalService` creates and verifies them, `GateEvaluator` derives the gate state from them, the trace
rules, the recorded spec run and the railguard, and `AuditReporter` reads the same facts for auditors. There is no stored
"gate open" flag: the state is always computed. `RefGuardHook` (pre-receive hook) and a tag ruleset protect the tags on the
server. See "Approval and gate path" on [diagrams.md](diagrams.md); usage is in
[gates-and-approvals.md](gates-and-approvals.md).

## Railguard

The spec states what must be in the implementation; the railguard (SR-018) finds what is in it without being specified.
`SpecRunner` starts behave with `SPECFLOW_TRACE_DIR`; `tools/exectrace.py` (standard-library `sys.monitoring`, started by one
import in every entry point) records each function of `tools/` that is entered, in the behave process and in every
subprocess, and the merged list is stored in `.specflow/results/last_run.json` (the committed G4 evidence, outside the
model/specs fingerprint). The G4 check compares it with a static inventory of all functions in `tools/`. Both lists are
opaque function keys, so inventory and trace can be provided by external commands (`specs/railguard.json`) for other
languages or embedded targets. The allowlist in `specs/railguard_allowlist.json` is part of the gated scope: the approvers
review every exception, and an allowlisted function that a scenario executed is an error, which keeps the book-keeping exact.
Configuration and provider contract: [gates-and-approvals.md](gates-and-approvals.md#railguard-functions-no-scenario-executed-g4).

## Threat model summary

Threats considered: prompt injection through input documents, agent writes to approved baselines, path traversal through
file tools, drift or tampering of model and specs, secrets leaking to the LLM provider, unreviewed AI edits. The mitigations
are the security requirements in the model (`kind = security`) and the guards above. Threat modelling as a method is out of
scope; the security constraints are the only security content of the model.

## Traceability

The trace chain and its rules are specified in [traceability.md](traceability.md). The trace and allocation diagrams on [diagrams.md](diagrams.md) are generated from the model.
