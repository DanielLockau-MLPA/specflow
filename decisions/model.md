# Decision log: model

Append-only. Entries are never edited or deleted.

## DL-001
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: Is the L1 requirement set complete?
- decision: L1 review finished, no gaps found.
- rationale: User statement in session: content comprehensible, no gaps.
- affected: SR-001, SR-045

## DL-002
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: Is the architecture model (with human confirmation and no dangling elements) acceptable?
- decision: Accepted after fixes: InputGuard ports, ConfirmationChannel, arrow direction convention (sender to receiver).
- rationale: Reviewed via generated diagrams; user said 'Looks good'.
- affected: DR-032, DR-024

## DL-005
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA
- question: Approve gate G1?
- decision: baseline/G1 created as signed tag.
- rationale: Signature verified against approvals/keys, signer id_rsa. Signed tags are the approval record.
- affected: N-001

## DL-006
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA
- question: Approve gate G2?
- decision: baseline/G2 created as signed tag.
- rationale: Signature verified against approvals/keys, signer id_rsa. Signed tags are the approval record.
- affected: DR-001

## DL-008
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA
- question: Gate G1 approval by stakeholder roles (supersedes the baseline/G1 tag in DL-005..007)?
- decision: Approved: seven per-role signed tags approval/G1/<role> created; gate G1 open.
- rationale: Verified with approve.py status: all roles valid, no drift. Prototype: one person holds all roles (allow_single_person=true). Old baseline/* tags no longer count.
- affected: N-001

## DL-009
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA
- question: Gate G2 approval by stakeholder roles (supersedes the baseline/G2 tag in DL-005..007)?
- decision: Approved: seven per-role signed tags approval/G2/<role> created; gate G2 open.
- rationale: Verified with approve.py status: all roles valid, no drift. Prototype: one person holds all roles (allow_single_person=true). Old baseline/* tags no longer count.
- affected: DR-001

## DL-011
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: Adapt approved model and specs to the per-role signed-tag approval design?
- decision: Approvals are signed tags approval/<gate>/<role> (newer supersedes older); waivers are signed tags waiver/<rule>/<element>; the gate state is derived (no baseline tag); invalidation is at gate-scope level with impact analysis naming affected elements; evidence bundle per gate; G4 roles implementation-team, quality-management, information-security plus passing scenarios. Features 06-08 rewritten (08 renamed approval_integrity). Re-approval of G2 and G3 required.
- rationale: Implementation had diverged from element-level records in DR-012..DR-020; tags give tamper evidence and history with git alone and need no extra store.
- affected: DR-012, DR-014, DR-016, DR-018, SR-012

## DL-012
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA
- question: Gate G2 re-approval after the change to per-role signed tags (DL-011)?
- decision: Approved: seven per-role tags approval/G2/<role>.1 created; gate G2 open. Older unversioned tags are revision 0 and superseded.
- rationale: Verified with approve.py status after the model changes of DL-011: all roles valid, no drift. Prototype: one person holds all roles (allow_single_person=true).
- affected: DR-014

## DL-014
- date: 2026-10-26
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: How are approvals re-signed when content changes?
- decision: Approval tags are named approval/<gate>/<role>.<n>; an unversioned tag is revision 0; the newest valid revision per role counts; older revisions stay as history.
- rationale: A fixed tag name could not be re-signed without deleting evidence; the dot suffix avoids a git ref file/directory conflict with unversioned tags.
- affected: DR-012

## DL-017
- date: 2026-10-27
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: How are requirements traced to their sources?
- decision: Sources are SRC-nnn items (model/05_sources.sysml) raised by STK-nnn stakeholders; needs cite sources directly (tracing as high as possible), UC/SR/DR inherit via the trace chain. Rules need-sourced, source-stakeholder, source-cited, source-traceable.
- rationale: Requirements may have several sources; tracing at need level avoids duplication. docs/sources/project-brief.md needs owner confirmation at G1.
- affected: SR-017, DR-033, DR-034, N-005, N-008

## DL-018
- date: 2026-10-27
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: Review findings: YAML remnant, drafts, waiver docs
- decision: YAML removed from DR-029 and specs (origin: early design); DRAFT markers removed from model docs; waivers documented in docs/waivers.md; delete of last element covered by a scenario.
- rationale: User review comments on the step implementation.
- affected: DR-029, SR-022, DR-028

## DL-021
- date: 2026-10-27
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: Align the architecture with the implemented structure?
- decision: Added AuditReporter (EvidenceBundle, AuditQuery) and RefGuardHook (RefProtectionOutsideAgent); GateEvaluator gets run and git ports; trace, impact and run read approvals (approvals is the base layer, unused approvalService trace/impact ports removed); waivers stay in ApprovalService; approval sequence shows the revision suffix.
- rationale: Cross-check found model/code divergence; the model was changed rather than the code. Diagrams regenerated.
- affected: DR-015, DR-020, DR-026, DR-031, DR-014

## DL-022
- date: 2026-10-27
- type: review
- participants: DanielLockau-MLPA
- question: Does docs/sources/project-brief.md faithfully summarize the original brief?
- decision: Confirmed by the requirements owner after review on 2026-10-27.
- rationale: SRC-001 depends on the summary; confirmation is evidence for G1 approval of the source mapping.
- affected: SRC-001, N-001, N-005, N-007, N-008

## DL-023
- date: 2026-11-02
- type: review
- participants: DanielLockau-MLPA, Copilot
- question: Is the architecture still consistent with the implementation after the proposal-branch unlock and out-of-band confirmation?
- decision: Architecture cross-check found four divergences to fix in the model: (1) MCP servers need an ApprovalPort connection to ApprovalService; (2) confirmation path runs via the MCP client (elicitation) or out-of-band signed confirmation, terminal-prompt fallback replaced by out-of-band; (3) operator configuration (SPECFLOW_ROOT, SPECFLOW_UNLOCK_BRANCHES, SPECFLOW_CONFIRM_MODE, exclusions) is not modelled; (4) DR-003 and its scenario must allow the operator-unlocked proposal branch.
- rationale: Review of model/40_architecture.sysml against tools/mcp_shared.py, tools/specflow_core.py and tools/confirm_oob.py; user asked for the edits through the MCP.
- affected: DR-003, DR-032, DR-013, SR-040

## DL-024
- date: 2026-11-03
- type: review
- participants: DanielLockau-MLPA, Copilot
- question: DL-023 was approved and committed manually instead of via the MCP flow; is this process deviation acceptable?
- decision: Noted deviation: the human approved the DL-023 record out-of-band and committed it by hand before the agent reported the result. Content is unchanged and correct; subsequent edits go through the MCP servers end to end.
- rationale: Client timeout (-32001) prevented the agent from seeing the completed call; transparency of the audit trail requires recording the deviation.
- affected: DR-032, SR-040

## DL-025
- date: 2026-11-03
- type: review
- participants: DanielLockau-MLPA, Copilot
- question: Should the toolchain adopt Doorstop or StrictDoc, or stay with the SysML v2 centred model, Gherkin specs and signed gates?
- decision: Keep the foundational MBSE-inspired, SysML v2 centred toolchain. Neither Doorstop nor StrictDoc is adopted. A feature comparison is documented in docs/tooling-comparison.md.
- rationale: Research on 2026-11-03 found no existing tool covering the SysML v2 model with architecture allocation and diagrams, signed per-role gates, agent-safe MCP access or the execution railguard. Doorstop and StrictDoc could replace only the trace checker and would add a second data model plus link conversion; the existing SysML v2 MCP servers need a REST API server, not git text files.
- affected: SR-020, DR-029

## DL-027
- date: 2026-12-04
- type: review
- participants: DanielLockau-MLPA, agent
- question: Are scenarios modelled in SysML v2 as verification definitions that verify requirements (WR-003)?
- decision: Deferred. The SysML-native verification def with objective/verify is not added now; scenario to model traceability stays with the @SR-... and @DR-... scenario tags.
- rationale: It is a model extension, not a transformation of existing content. Deferring loses no traceability and drops no approved use case; the migration verifies that the set of links is identical before and after. The Pilot already accepts the construct, so it can be added later.
- affected: SR-014, DR-006
- request-key: wr-003-verification-def-deferred

## DL-028
- date: 2026-12-04
- type: review
- participants: DanielLockau-MLPA, agent
- question: How do the trace links become standard SysML v2, and how is conformance validated (WR-003)?
- decision: derives is a standard derivation connection; covers, exercises, cites and raisedBy are dependencies annotated with the TraceMetadata definitions; labels and IDs are unchanged; kind stays an attribute documented as a specflow extension; refinement is not used. The OMG Pilot Implementation is optional locally (--pilot or SPECFLOW_VALIDATOR=pilot), required in CI, and required by gates with the pilot option, which fail closed when it is missing (DR-041, DR-042). Release 1.3.0 reads both notations (dual-read); removing the plain notation is a breaking change for 2.0.0 (DR-043). A migration tool converts the model and aborts when the set of (label, from, to) links would change. The model and specs are re-approved in one gated change (G1 to G4).
- rationale: The Pilot is the reference implementation and rejects dangling references and missing imports that the lenient sysml-v2-lsp accepts; standard relations make the trace readable by SysON and other tools; dual-read and a link-preserving migration keep traceability and approved use cases intact; the optional local use avoids forcing a JDK and a 126 MB kernel on every contributor, while CI still enforces conformance.
- affected: SR-004, SR-013, SR-016
- request-key: wr-003-standard-trace-notation

## DL-030
- date: 2026-12-08
- type: review
- participants: DanielLockau-MLPA, AI agent
- question: WR-011: how are decision-log entries bound to a human confirmation?
- decision: With SPECFLOW_CONFIRM_MODE=oob the SSH-signed confirmation is stored in the entry (DR-044). The signed text covers stage, kind, participants, question, decision, rationale, affected, supersedes, status and the confirmed revision (branch@sha); the DL ID is not signed because it is assigned after confirmation. `specflow decisions verify` checks entries; entries before the first signed one are legacy, later unsigned or invalid ones are problems. Gates fail on these only when the gate sets decision_signatures in approvals/gates.json.
- rationale: Keeps the log append-only (DR-021) and makes each entry attributable to a registered key without a second tool. The structural legacy cut-over needs no configuration; enforcement is opt-in so existing projects keep working. Elicit-mode entries stay unsigned; removing a key invalidates entries it signed.
- affected: DR-044, DR-021, SR-007, SR-030
- request-key: wr-011-design
