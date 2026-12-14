// SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
// SPDX-License-Identifier: MIT

package DesignRequirements {
    doc /* L2 design requirements. Each derives from L1 requirements and is allocated to a part in package Architecture. */
    private import RequirementDerivation::*;
    private import SystemRequirements::*;

    requirement def DesignRequirement {
        attribute kind : SystemRequirements::Kind;
        attribute status : ScalarValues::String;
    }

    // Model MCP server
    requirement <'DR-001'> ModelMcpTools : DesignRequirement {
        doc /* The model MCP server shall expose tools to list, read, search and validate model elements, query traces, render views, and propose edits. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-002'> ValidationWithLocation : DesignRequirement {
        doc /* Validation shall delegate to a replaceable parser backend and return each finding with file, line, element ID and severity. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-003'> ProposeOnBranchOnly : DesignRequirement {
        doc /* Propose-edit tools shall write only to branches matching proposal/*, and shall refuse any write to a baseline ref or to a file of an approved baseline, unless the operator unlocked that proposal branch (DR-035); an unlocked write shall be marked in the confirmation request and in the commit trailer, and still requires human confirmation. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-004'> AiAuthorshipMarking : DesignRequirement {
        doc /* Every commit created through an agent session shall carry an AI-authorship trailer and the session identity, and its content shall have status DRAFT. */
        attribute :>> kind = Kind::security;
    }

    // Spec MCP server and runner
    requirement <'DR-005'> SpecMcpTools : DesignRequirement {
        doc /* The spec MCP server shall expose tools to list specifications, draft scenarios from model elements, propose edits on proposal branches, run specs, and report coverage. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-006'> ScenarioIdTags : DesignRequirement {
        doc /* Every scenario shall carry one tag per verified model element ID in the form @<ID>, for example @SR-005; scenarios without a valid tag are invalid. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-007'> HeadlessSpecRun : DesignRequirement {
        doc /* The spec runner shall execute all scenarios headless and emit a machine-readable result per scenario with its ID tags, status and duration. */
        attribute :>> kind = Kind::functional;
    }

    // Trace service
    requirement <'DR-008'> TraceIndex : DesignRequirement {
        doc /* The trace service shall build a trace graph from model relations and spec tags, serialised deterministically (sorted, no timestamps) for identical input. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-009'> TraceRules : DesignRequirement {
        doc /* The trace service shall evaluate rule sets per stage: needs (every need covered by a use case), model (derivation and allocation completeness), spec (requirement verified, scenario tags valid), and report violations by rule and element ID. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-010'> StaleReferenceDetection : DesignRequirement {
        doc /* The trace service shall detect references to IDs that no longer exist or whose content hash changed since the link was approved. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-011'> CoverageReportFormat : DesignRequirement {
        doc /* Coverage reports shall be produced as JSON and Markdown with a stable ordering and a summary per level and per gate. */
        attribute :>> kind = Kind::functional;
    }

    // Approvals, gates, impact
    requirement <'DR-012'> ApprovalRecord : DesignRequirement {
        doc /* An approval shall be a signed git tag named approval/<gate>/<role>.<revision>, created by a registered human approver for the gate scope at one commit (HEAD by default; an approver may name an earlier commit, e.g. a stable baseline, even if the gate scope changed since, in which case the gate stays closed at HEAD); the signature gives approver identity and date, the tag name gives role and gate, the tag message gives the rationale, and the content hash is computed from the scope at the tagged commit. A newer approval of the same role supersedes older ones, which stay in the history. The approvals of one gate revision are all on the same commit; an approval on a later commit starts a new revision that every role must sign again. */
        attribute :>> kind = Kind::normative;
    }
    requirement <'DR-013'> ApproverEligibility : DesignRequirement {
        doc /* The approval service shall accept an approval only if its signing key is registered in approvals/keys and mapped to the role in approvals/roles.json; agents hold no registered key. A gate whose approvals all come from one person shall open only if single-person approval is explicitly allowed in the gate configuration, and the status shall report it. */
        attribute :>> kind = Kind::normative;
    }
    requirement <'DR-014'> GateEvaluation : DesignRequirement {
        doc /* The gate evaluator shall derive the gate state and open a gate only if all required roles hold valid approvals on the same commit for the current scope content, the trace rules of the gate report no unwaived gap, no AI-authored change in scope is unreviewed, and for the implementation gate all scenarios pass. No separate gate-open record exists. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-015'> WaiverRecord : DesignRequirement {
        doc /* A waiver shall be a signed git tag named waiver/<rule>/<element> by a registered human approver, with the rationale and an expiry date in the tag message; it shall be listed in every report, and a waiver without rationale, with a past expiry or without a registered signer shall be ignored. */
        attribute :>> kind = Kind::normative;
    }
    requirement <'DR-016'> ApprovalInvalidation : DesignRequirement {
        doc /* When the content of a gate scope changes, the approval service shall report every approval of that gate as stale, leave approvals of gates with unchanged scope valid, and retain all approval tags. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-017'> ImpactAnalysis : DesignRequirement {
        doc /* The impact analyzer shall compute, from the trace graph, all upstream and downstream elements and scenarios affected by a changed element. */
        attribute :>> kind = Kind::functional;
    }

    // Baselines and evidence
    requirement <'DR-018'> TamperEvidentApprovals : DesignRequirement {
        doc /* Approval and waiver tags shall be tamper-evident: a tag that is unsigned, signed by an unregistered key or altered shall be reported as invalid, and no agent-facing tool shall create, move or delete approval or waiver refs. Protection of these refs on the git host is a deployment requirement. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-019'> DriftDetection : DesignRequirement {
        doc /* Verification shall compute the scope content hash at each approval and report every file of the gate scope that differs from the current content. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-020'> EvidenceBundle : DesignRequirement {
        doc /* Per gate, the system shall write an evidence bundle containing the scope content hashes, the approvals, the waivers, the spec results, the trace report and the tool versions, so that requirement-to-test evidence can be inspected later. */
        attribute :>> kind = Kind::normative;
    }
    requirement <'DR-021'> DecisionLogFormat : DesignRequirement {
        doc /* The decision log shall be an append-only text file per stage; each entry has a unique ID, date, participants, question, decision, rationale and affected element IDs. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-022'> WorkflowPrompts : DesignRequirement {
        doc /* The system shall provide MCP prompts for the Q&A and review phases that instruct the agent to ask questions first, record outcomes in the decision log, and never claim approval. */
        attribute :>> kind = Kind::functional;
    }

    // Security
    requirement <'DR-023'> PathContainment : DesignRequirement {
        doc /* Every file path received by a tool shall be resolved to a canonical path, symlinks resolved, and rejected if outside the workspace root or inside a protected directory. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-024'> UntrustedContentHandling : DesignRequirement {
        doc /* Content from input documents shall be returned to the agent labelled as untrusted data, and all agent-facing MCP traffic shall pass through the input guard, which requests human confirmation (DR-032) for state-changing tool calls. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-025'> ConfidentialityExclusions : DesignRequirement {
        doc /* A configurable exclusion list of paths and classification markers shall prevent matching content from being returned by any tool; exclusions shall be logged. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-026'> RefProtectionOutsideAgent : DesignRequirement {
        doc /* The agent identity shall have no credentials for baseline refs; protection shall be enforced by git hooks or host branch protection in addition to the checks in the servers. */
        attribute :>> kind = Kind::security;
    }

    requirement <'DR-032'> HumanConfirmationChannel : DesignRequirement {
        doc /* Confirmation of a state-changing tool call shall be requested from the human through a channel outside the agent session (client confirmation dialog, or a confirmation signed by a registered approver key in a separate terminal); the agent shall receive only the decision, and a missing, unsigned, unverifiable or negative answer shall abort the call. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-033'> SourceTraceRules : DesignRequirement {
        doc /* The trace service shall evaluate the source rules need-sourced, source-stakeholder and source-cited in stage needs, and source-traceable in stage model, where a use case or requirement reaches a source if a covers, derives or cites chain leads to it; sources are cited at the highest possible level and inherited downwards. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-034'> SourceDeclaration : DesignRequirement {
        doc /* Requirement sources shall be declared as SysML items with the short name SRC-<number>, a kind (norm, communication or document) and a reference to the written source; stakeholders shall be declared as parts with the short name STK-<number>; needs link to sources with 'cites' and sources link to stakeholders with 'raisedBy' dependencies. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-035'> OperatorControlledSettings : DesignRequirement {
        doc /* Security-relevant settings (workspace root, unlocked proposal branches, confirmation mode and timeout, confidentiality exclusions) shall be read only from the operator configuration at server start; no tool input or agent-reachable file shall set or change them, and a change takes effect only after a restart. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-036'> FunctionExecutionTrace : DesignRequirement {
        doc /* Spec runs shall record every function of the implementation that is entered, in the spec runner process and in every subprocess it starts; the built-in provider for Python code shall use only the Python standard library (sys.monitoring). The recorded functions, and whether the trace is complete, shall be stored with the run result, and a run without a trace shall not count as evidence for the railguard check. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-037'> UnexecutedFunctionGate : DesignRequirement {
        doc /* The gate evaluator shall compare the functions found by static analysis of the implementation with the functions recorded in the spec run, and keep the implementation gate closed for each function that was not entered and is not listed in the allowlist, and for each function that is listed in the allowlist although it was entered (the allowlist shall contain only functions that no scenario executes, so that its book-keeping stays exact); an allowlist entry needs a reason, entries without a reason are ignored, and the allowlist lies in the gated specification scope. */
        attribute :>> kind = Kind::security;
    }

    requirement <'DR-038'> RailguardProviderContract : DesignRequirement {
        doc /* The function inventory and the function trace of the railguard check shall come from providers that are language independent: without configuration the built-in Python providers are used; otherwise the commands named in the gated file specs/railguard.json are executed without a shell in the workspace root and shall print a JSON object with schema version 1 and a list of opaque function keys, the trace provider additionally stating whether its trace is complete. A provider that fails or prints an invalid answer shall keep the implementation gate closed, and an incomplete trace shall be recorded with the run result and be visible in the gate report. */
        attribute :>> kind = Kind::functional;
    }

    requirement <'DR-039'> CiTrustAnchorFromBase : DesignRequirement {
        doc /* When gates are evaluated for a change under review, the approver keys, the role assignments and the gate definitions (approvals/keys, approvals/roles.json, approvals/gates.json) shall be read from the revision the change is merged into and not from the change itself, so that a change cannot add a key, a role or a weaker gate for its own approval; a missing revision shall be an error. Approvals shall stay valid across a merge commit that leaves the scope of the gate unchanged. */
        attribute :>> kind = Kind::security;
    }
    requirement <'DR-040'> CiMergeGate : DesignRequirement {
        doc /* The repository shall provide one CI entry point that every hosted pipeline only calls: for every change it shall run linting, unit tests, model validation, the trace check and a fresh spec run (not the stored run result) and report every failing step; for changes into a protected branch it shall additionally evaluate the gates G1 to G4, G4 including a spec run. The hosted pipeline shall run with read-only repository permissions, shall not run code of untrusted changes with write access or secrets, and shall be documented together with the required branch and tag protection and the merge method (merge commits only). */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-041'> ReferenceValidatorBackend : DesignRequirement {
        doc /* The model validation shall be able to use the SysML v2 reference implementation (OMG Pilot Implementation) as a selectable backend: all model files shall be validated as one unit, findings shall be mapped back to file and line, and the reference implementation shall be installed from a pinned, checksum-verified release only. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-042'> ReferenceValidatorRequired : DesignRequirement {
        doc /* The CI entry point shall validate the model with the reference implementation and fail when it is missing or reports errors; a gate whose definition enables the pilot option shall stay closed, failing closed, when the reference implementation is missing or reports errors. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-043'> StandardTraceNotation : DesignRequirement {
        doc /* Trace links shall use standard SysML v2 notation: derives as a derivation connection, covers, exercises, cites and raisedBy as dependencies annotated with the TraceMetadata definitions, with unchanged labels and IDs. The tools shall read the old plain-dependency notation and the new notation until the next major version, and the migration tool shall abort when the set of (label, from, to) links would change. */
        attribute :>> kind = Kind::functional;
    }

    requirement <'DR-044'> DecisionSignature : DesignRequirement {
        doc /* A decision log entry recorded after an out-of-band human confirmation shall store that confirmation, the SSH signature of the confirming principal over the entry content and the confirmed revision, together with the principal and key fingerprint. The system shall provide a command that verifies every entry against the registered keys; entries before the first signed entry are legacy, later unsigned or invalid entries are reported, and a gate whose definition enables the decision signature option shall stay closed while any is reported. */
        attribute :>> kind = Kind::normative;
    }

    requirement <'DR-045'> UseCasePattern : DesignRequirement {
        doc /* Use cases shall name the performers of a step inside the step itself, as a named reference (ref part performer_<actor> :> <actor>) to the subject or an actor, and shall nest an alternative flow in the main-flow step where it branches; they shall not contain perform statements. Model validation shall warn about perform statements in use cases and about a performer reference that names neither the subject nor an actor of its use case, and a migration tool shall convert the old forms, aborting when use case IDs or action names would change. The old forms stay accepted until the next major version. */
        attribute :>> kind = Kind::functional;
    }

    // Quality and format
    requirement <'DR-027'> ViewExport : DesignRequirement {
        doc /* The system shall export diagrams as Mermaid text and provide model files loadable in SysON for graphical review. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-046'> SysonNormalisation : DesignRequirement {
        doc /* Text exported from SysON shall be normalised to the repository form (a step that SysON splits into a reference and a separate definition is folded back, tab indentation is converted), and a report shall list the elements, action names and doc texts (whitespace and quote characters ignored) that were added or removed against the files in model/ together with a unified diff, so edits made in SysON are visible. The normaliser shall never write into model/ or another gated path; changes reach the model only through a model-mcp proposal. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-047'> SysonRoundTrip : DesignRequirement {
        doc /* An optional command set shall upload the model files into a SysON project (push), download the project as SysML text (pull) and check that the SysON server offers the capabilities the round trip uses (check). Push shall create the project and shall replace an existing project only on explicit request. Pull shall write only into a scratch directory outside the gated paths; its result is untrusted input that reaches the model only through the difference report and a model-mcp proposal. An unreachable SysON server shall produce a clear error and shall not affect any other command. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-048'> SysonDefaultViews : DesignRequirement {
        doc /* The SysON push command shall, unless disabled on request, add a generated default view set (stakeholder, source and need connectivity; use case coverage of needs; need to system requirement and system to design requirement traceability; one requirements table per requirement level) that exposes the model elements by ID or the requirement packages recursively, and shall create one representation per generated view (a diagram, or a requirements table for table views), because SysON does not create diagrams from uploaded view statements. The generated views shall not become part of the model: pull shall skip them and no file under the gated paths shall be written. */
        attribute :>> kind = Kind::functional;
    }
    requirement <'DR-028'> StableIdScheme : DesignRequirement {
        doc /* IDs shall be declared as SysML short names, follow the pattern <PREFIX>-<number> with the prefixes N, SRC, STK, UC, SR and DR, be unique across the workspace, and never be reused after deletion. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-029'> OpenFormatsOnly : DesignRequirement {
        doc /* Persistent artifacts shall be limited to .sysml, .feature, JSON and Markdown files in the repository. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-030'> HeadlessCli : DesignRequirement {
        doc /* Validation, trace checks, spec runs and gate evaluation shall also be available as CLI commands returning non-zero exit codes on failure for CI use. */
        attribute :>> kind = Kind::quality;
    }
    requirement <'DR-031'> AuditQuery : DesignRequirement {
        doc /* The system shall provide a query for approvals, waivers, changes, test evidence and integrity status per baseline, usable without the agent. */
        attribute :>> kind = Kind::functional;
    }

    // Derivation L2 -> L1
    #derivation connection 'DR-001 derives SR-011' {
        end #original ::> AgentAccessViaMcp;
        end #derive ::> ModelMcpTools;
    }
    #derivation connection 'DR-001 derives SR-004' {
        end #original ::> ValidateModel;
        end #derive ::> ModelMcpTools;
    }
    #derivation connection 'DR-002 derives SR-004' {
        end #original ::> ValidateModel;
        end #derive ::> ValidationWithLocation;
    }
    #derivation connection 'DR-003 derives SR-040' {
        end #original ::> NoAgentWriteToBaseline;
        end #derive ::> ProposeOnBranchOnly;
    }
    #derivation connection 'DR-003 derives SR-002' {
        end #original ::> DraftModelFromBaseline;
        end #derive ::> ProposeOnBranchOnly;
    }
    #derivation connection 'DR-004 derives SR-045' {
        end #original ::> AiContributionMarked;
        end #derive ::> AiAuthorshipMarking;
    }
    #derivation connection 'DR-005 derives SR-011' {
        end #original ::> AgentAccessViaMcp;
        end #derive ::> SpecMcpTools;
    }
    #derivation connection 'DR-005 derives SR-003' {
        end #original ::> DraftSpecFromModel;
        end #derive ::> SpecMcpTools;
    }
    #derivation connection 'DR-006 derives SR-003' {
        end #original ::> DraftSpecFromModel;
        end #derive ::> ScenarioIdTags;
    }
    #derivation connection 'DR-006 derives SR-014' {
        end #original ::> SpecTraceCompleteness;
        end #derive ::> ScenarioIdTags;
    }
    #derivation connection 'DR-007 derives SR-006' {
        end #original ::> ExecuteSpecs;
        end #derive ::> HeadlessSpecRun;
    }
    #derivation connection 'DR-007 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> HeadlessSpecRun;
    }
    #derivation connection 'DR-008 derives SR-016' {
        end #original ::> TraceQuery;
        end #derive ::> TraceIndex;
    }
    #derivation connection 'DR-008 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> TraceIndex;
    }
    #derivation connection 'DR-009 derives SR-013' {
        end #original ::> ModelTraceCompleteness;
        end #derive ::> TraceRules;
    }
    #derivation connection 'DR-009 derives SR-014' {
        end #original ::> SpecTraceCompleteness;
        end #derive ::> TraceRules;
    }
    #derivation connection 'DR-010 derives SR-016' {
        end #original ::> TraceQuery;
        end #derive ::> StaleReferenceDetection;
    }
    #derivation connection 'DR-011 derives SR-005' {
        end #original ::> CoverageReport;
        end #derive ::> CoverageReportFormat;
    }
    #derivation connection 'DR-011 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> CoverageReportFormat;
    }
    #derivation connection 'DR-012 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> ApprovalRecord;
    }
    #derivation connection 'DR-012 derives SR-008' {
        end #original ::> ApprovalGates;
        end #derive ::> ApprovalRecord;
    }
    #derivation connection 'DR-013 derives SR-031' {
        end #original ::> SegregationOfDuties;
        end #derive ::> ApproverEligibility;
    }
    #derivation connection 'DR-014 derives SR-008' {
        end #original ::> ApprovalGates;
        end #derive ::> GateEvaluation;
    }
    #derivation connection 'DR-014 derives SR-015' {
        end #original ::> TraceGateEnforcement;
        end #derive ::> GateEvaluation;
    }
    #derivation connection 'DR-015 derives SR-015' {
        end #original ::> TraceGateEnforcement;
        end #derive ::> WaiverRecord;
    }
    #derivation connection 'DR-015 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> WaiverRecord;
    }
    #derivation connection 'DR-016 derives SR-012' {
        end #original ::> ApprovalReset;
        end #derive ::> ApprovalInvalidation;
    }
    #derivation connection 'DR-017 derives SR-010' {
        end #original ::> ChangeImpactAnalysis;
        end #derive ::> ImpactAnalysis;
    }
    #derivation connection 'DR-018 derives SR-041' {
        end #original ::> TamperEvidentBaselines;
        end #derive ::> TamperEvidentApprovals;
    }
    #derivation connection 'DR-018 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> TamperEvidentApprovals;
    }
    #derivation connection 'DR-019 derives SR-041' {
        end #original ::> TamperEvidentBaselines;
        end #derive ::> DriftDetection;
    }
    #derivation connection 'DR-020 derives SR-032' {
        end #original ::> RequirementsToTestEvidence;
        end #derive ::> EvidenceBundle;
    }
    #derivation connection 'DR-021 derives SR-007' {
        end #original ::> DecisionLog;
        end #derive ::> DecisionLogFormat;
    }
    #derivation connection 'DR-021 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> DecisionLogFormat;
    }
    #derivation connection 'DR-044 derives SR-007' {
        end #original ::> DecisionLog;
        end #derive ::> DecisionSignature;
    }
    #derivation connection 'DR-044 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> DecisionSignature;
    }
    #derivation connection 'DR-045 derives SR-004' {
        end #original ::> ValidateModel;
        end #derive ::> UseCasePattern;
    }
    #derivation connection 'DR-022 derives SR-001' {
        end #original ::> QAndABeforeDrafting;
        end #derive ::> WorkflowPrompts;
    }
    #derivation connection 'DR-022 derives SR-007' {
        end #original ::> DecisionLog;
        end #derive ::> WorkflowPrompts;
    }
    #derivation connection 'DR-023 derives SR-042' {
        end #original ::> RestrictedFileAccess;
        end #derive ::> PathContainment;
    }
    #derivation connection 'DR-024 derives SR-043' {
        end #original ::> UntrustedInputHandling;
        end #derive ::> UntrustedContentHandling;
    }
    #derivation connection 'DR-032 derives SR-043' {
        end #original ::> UntrustedInputHandling;
        end #derive ::> HumanConfirmationChannel;
    }
    #derivation connection 'DR-032 derives SR-045' {
        end #original ::> AiContributionMarked;
        end #derive ::> HumanConfirmationChannel;
    }
    #derivation connection 'DR-025 derives SR-044' {
        end #original ::> NoSecretsToLlm;
        end #derive ::> ConfidentialityExclusions;
    }
    #derivation connection 'DR-026 derives SR-040' {
        end #original ::> NoAgentWriteToBaseline;
        end #derive ::> RefProtectionOutsideAgent;
    }
    #derivation connection 'DR-027 derives SR-009' {
        end #original ::> RenderViews;
        end #derive ::> ViewExport;
    }
    #derivation connection 'DR-046 derives SR-009' {
        end #original ::> RenderViews;
        end #derive ::> SysonNormalisation;
    }
    #derivation connection 'DR-047 derives SR-009' {
        end #original ::> RenderViews;
        end #derive ::> SysonRoundTrip;
    }
    #derivation connection 'DR-048 derives SR-009' {
        end #original ::> RenderViews;
        end #derive ::> SysonDefaultViews;
    }
    #derivation connection 'DR-028 derives SR-022' {
        end #original ::> UnambiguousIds;
        end #derive ::> StableIdScheme;
    }
    #derivation connection 'DR-029 derives SR-020' {
        end #original ::> OpenFormats;
        end #derive ::> OpenFormatsOnly;
    }
    #derivation connection 'DR-030 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> HeadlessCli;
    }
    #derivation connection 'DR-033 derives SR-017' {
        end #original ::> RequirementSourceTraceability;
        end #derive ::> SourceTraceRules;
    }
    #derivation connection 'DR-034 derives SR-017' {
        end #original ::> RequirementSourceTraceability;
        end #derive ::> SourceDeclaration;
    }
    #derivation connection 'DR-035 derives SR-040' {
        end #original ::> NoAgentWriteToBaseline;
        end #derive ::> OperatorControlledSettings;
    }
    #derivation connection 'DR-035 derives SR-044' {
        end #original ::> NoSecretsToLlm;
        end #derive ::> OperatorControlledSettings;
    }
    #derivation connection 'DR-036 derives SR-018' {
        end #original ::> NoUnexecutedImplementation;
        end #derive ::> FunctionExecutionTrace;
    }
    #derivation connection 'DR-036 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> FunctionExecutionTrace;
    }
    #derivation connection 'DR-037 derives SR-018' {
        end #original ::> NoUnexecutedImplementation;
        end #derive ::> UnexecutedFunctionGate;
    }
    #derivation connection 'DR-037 derives SR-015' {
        end #original ::> TraceGateEnforcement;
        end #derive ::> UnexecutedFunctionGate;
    }
    #derivation connection 'DR-038 derives SR-018' {
        end #original ::> NoUnexecutedImplementation;
        end #derive ::> RailguardProviderContract;
    }
    #derivation connection 'DR-038 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> RailguardProviderContract;
    }
    #derivation connection 'DR-039 derives SR-041' {
        end #original ::> TamperEvidentBaselines;
        end #derive ::> CiTrustAnchorFromBase;
    }
    #derivation connection 'DR-039 derives SR-031' {
        end #original ::> SegregationOfDuties;
        end #derive ::> CiTrustAnchorFromBase;
    }
    #derivation connection 'DR-040 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> CiMergeGate;
    }
    #derivation connection 'DR-040 derives SR-015' {
        end #original ::> TraceGateEnforcement;
        end #derive ::> CiMergeGate;
    }
    #derivation connection 'DR-031 derives SR-032' {
        end #original ::> RequirementsToTestEvidence;
        end #derive ::> AuditQuery;
    }
    #derivation connection 'DR-031 derives SR-030' {
        end #original ::> ChangeRecords;
        end #derive ::> AuditQuery;
    }
    #derivation connection 'DR-041 derives SR-004' {
        end #original ::> ValidateModel;
        end #derive ::> ReferenceValidatorBackend;
    }
    #derivation connection 'DR-042 derives SR-015' {
        end #original ::> TraceGateEnforcement;
        end #derive ::> ReferenceValidatorRequired;
    }
    #derivation connection 'DR-042 derives SR-021' {
        end #original ::> CiReproducible;
        end #derive ::> ReferenceValidatorRequired;
    }
    #derivation connection 'DR-043 derives SR-013' {
        end #original ::> ModelTraceCompleteness;
        end #derive ::> StandardTraceNotation;
    }
    #derivation connection 'DR-043 derives SR-016' {
        end #original ::> TraceQuery;
        end #derive ::> StandardTraceNotation;
    }
}
