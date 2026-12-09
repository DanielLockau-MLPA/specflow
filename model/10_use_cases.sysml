// SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
// SPDX-License-Identifier: MIT

package ProjectUseCases {
    doc /* Use cases covering the needs. */
    private import TraceMetadata::*;
    private import ProjectNeeds::*;
    private import SystemRequirements::*;

    part def AiAgent;
    part def ProjectSystem { doc /* The system of interest: MCP servers, validation/coverage tooling, decision log, gate enforcement. */ }
    part agent : AiAgent;

    use case <'UC-01'> ElicitRequirements {
        doc /* Requirements owner supplies inputs; agent runs a Q&A; both record an agreed requirement baseline (G1). */
        subject system : ProjectSystem;
        actor owner : Stakeholder;
        actor ai : AiAgent;
        actor reviewers : Stakeholder[1..*];
        objective { doc /* Agreed, baselined needs and requirements (G1). Precondition: input documents available. Postcondition: gate G1 open and decisions logged. */ }

        action main {
            action supplyInputs {
                ref part performer_owner :> owner;
                // Failure: input contains instructions aimed at the agent
                action altUntrustedInput {
                    ref part performer_ai :> ai;
                    doc /* Agent flags embedded instructions, ignores them, and asks the operator to confirm. */
                }
            }
            then action askQuestions {
                ref part performer_ai :> ai;
            }
            then action answerQuestions {
                ref part performer_owner :> owner;
            }
            then action recordDecisions {
                ref part performer_system :> system;
            }
            then action draftBaseline {
                ref part performer_ai :> ai;
                // Alternative: owner or reviewer rejects the draft
                action altRejected {
                    ref part performer_reviewers :> reviewers;
                    doc /* From draftBaseline/approveBaseline: reviewer rejects; return to askQuestions with the rejection reason logged. */
                }
            }
            then action approveBaseline {
                ref part performer_reviewers :> reviewers;
            }
        }
    }

    use case <'UC-02'> DraftModel {
        doc /* Agent drafts the SysML v2 model from the baseline; unresolved questions go to the decision log. */
        subject system : ProjectSystem;
        actor ai : AiAgent;
        actor engineer : Stakeholder;
        objective { doc /* Draft model on a non-baseline branch. Precondition: G1 passed. Postcondition: draft validated, open questions logged. */ }

        action main {
            action readBaseline {
                ref part performer_ai :> ai;
            }
            then action askClarifyingQuestions {
                ref part performer_ai :> ai;
            }
            then action answerQuestions {
                ref part performer_engineer :> engineer;
            }
            then action proposeModelOnBranch {
                ref part performer_ai :> ai;
                action altBaselineWriteAttempt {
                    ref part performer_system :> system;
                    doc /* Agent attempts to write to the approved baseline; the system denies and logs the attempt. */
                }
            }
            then action validateModel {
                ref part performer_system :> system;
                action altValidationFails {
                    ref part performer_ai :> ai;
                    doc /* From validateModel: errors reported with location; agent corrects and re-validates; after repeated failure hands over to the engineer. */
                }
            }
            then action reportOpenQuestions {
                ref part performer_ai :> ai;
            }
        }
    }

    use case <'UC-03'> ReviewAndApproveModel {
        doc /* Review team modifies the model; all stakeholders approve (G2). */
        subject system : ProjectSystem;
        actor engineer : Stakeholder;
        actor reviewers : Stakeholder[1..*];
        actor ai : AiAgent { doc /* May suggest edits during modifyModel on a branch; no approval rights. */ }
        objective { doc /* Model approved by all required roles (G2). Precondition: validated draft. Postcondition: gate G2 open, coverage complete. */ }

        action main {
            action presentViews {
                ref part performer_system :> system;
            }
            then action collectComments {
                ref part performer_reviewers :> reviewers;
                action altChangesRequested {
                    ref part performer_reviewers :> reviewers;
                    doc /* A reviewer requests changes; loop to modifyModel; earlier approvals are reset if the change affects approved elements. */
                }
            }
            then action modifyModel {
                ref part performer_engineer :> engineer;
            }
            then action checkCoverage {
                ref part performer_system :> system;
                action altCoverageGap {
                    ref part performer_system :> system;
                    doc /* checkCoverage lists gaps; gate G2 stays closed until resolved or waived by a recorded decision. */
                }
            }
            then action recordApprovals {
                ref part performer_system :> system;
                action altAgentApproval {
                    ref part performer_system :> system;
                    doc /* An approval attributed to the AI agent is rejected. */
                }
            }
            then action openGate {
                ref part performer_system :> system;
            }
        }
    }

    #Exercises dependency 'UC-01 exercises SR-001' from ElicitRequirements to SystemRequirements::QAndABeforeDrafting;
    #Exercises dependency 'UC-01 exercises SR-007' from ElicitRequirements to SystemRequirements::DecisionLog;
    #Exercises dependency 'UC-01 exercises SR-043' from ElicitRequirements to SystemRequirements::UntrustedInputHandling;
    #Exercises dependency 'UC-01 exercises SR-042' from ElicitRequirements to SystemRequirements::RestrictedFileAccess;
    #Exercises dependency 'UC-01 exercises SR-044' from ElicitRequirements to SystemRequirements::NoSecretsToLlm;
    #Exercises dependency 'UC-02 exercises SR-002' from DraftModel to SystemRequirements::DraftModelFromBaseline;
    #Exercises dependency 'UC-02 exercises SR-011' from DraftModel to SystemRequirements::AgentAccessViaMcp;
    #Exercises dependency 'UC-02 exercises SR-004' from DraftModel to SystemRequirements::ValidateModel;
    #Exercises dependency 'UC-02 exercises SR-040' from DraftModel to SystemRequirements::NoAgentWriteToBaseline;
    #Exercises dependency 'UC-03 exercises SR-005' from ReviewAndApproveModel to SystemRequirements::CoverageReport;
    #Exercises dependency 'UC-03 exercises SR-008' from ReviewAndApproveModel to SystemRequirements::ApprovalGates;
    #Exercises dependency 'UC-03 exercises SR-009' from ReviewAndApproveModel to SystemRequirements::RenderViews;
    #Exercises dependency 'UC-03 exercises SR-031' from ReviewAndApproveModel to SystemRequirements::SegregationOfDuties;

    use case <'UC-04'> ReviewModelWithAgent {
        doc /* Engineers and agent run a Q&A on the approved model to reach shared understanding. */
        subject system : ProjectSystem;
        actor engineer : Stakeholder;
        actor ai : AiAgent;
        objective { doc /* Shared understanding of the model before specification work. Precondition: G2 passed. Postcondition: understanding and open points logged. */ }

        action main {
            action provideModelContext {
                ref part performer_system :> system;
            }
            then action summariseModel {
                ref part performer_ai :> ai;
                action altModelDefectFound {
                    ref part performer_ai :> ai;
                    doc /* Agent finds an inconsistency or gap; it is logged and routed to UC-08, never fixed in the baseline directly. */
                }
            }
            then action askQuestions {
                ref part performer_ai :> ai;
            }
            then action answerQuestions {
                ref part performer_engineer :> engineer;
            }
            then action confirmUnderstanding {
                ref part performer_engineer :> engineer;
            }
            then action recordUnderstanding {
                ref part performer_system :> system;
            }
        }
    }

    use case <'UC-05'> DraftSpecification {
        doc /* Agent drafts executable specification from the model, tagged with model IDs. */
        subject system : ProjectSystem;
        actor ai : AiAgent;
        actor engineer : Stakeholder;
        objective { doc /* Draft specification on a non-baseline branch. Precondition: G2 passed and UC-04 done. Postcondition: scenarios executable, tagged, gaps listed. */ }

        action main {
            action provideModelElements {
                ref part performer_system :> system;
            }
            then action draftScenarios {
                ref part performer_ai :> ai;
                action altNoScenarioPossible {
                    ref part performer_system :> system;
                    doc /* A requirement is not testable as written; it is flagged and routed to UC-08. */
                }
            }
            then action tagWithModelIds {
                ref part performer_ai :> ai;
            }
            then action executeSpecs {
                ref part performer_system :> system;
            }
            then action reportCoverage {
                ref part performer_system :> system;
            }
            then action reviewDraftHandover {
                ref part performer_engineer :> engineer;
            }
        }
    }

    use case <'UC-06'> ReviewAndApproveSpecification {
        doc /* Review team modifies specs; all stakeholders approve (G3). */
        subject system : ProjectSystem;
        actor engineer : Stakeholder;
        actor reviewers : Stakeholder[1..*];
        objective { doc /* Specification approved by all required roles (G3). Precondition: executable draft. Postcondition: gate G3 open, every requirement has a passing scenario or recorded waiver. */ }

        action main {
            action collectComments {
                ref part performer_reviewers :> reviewers;
                action altChangesRequested {
                    ref part performer_reviewers :> reviewers;
                    doc /* Loop to modifySpecs; approvals reset if approved items change. */
                }
            }
            then action modifySpecs {
                ref part performer_engineer :> engineer;
            }
            then action executeSpecs {
                ref part performer_system :> system;
                action altSpecFails {
                    ref part performer_system :> system;
                    doc /* Failing scenario blocks the gate until fixed or the spec/model is corrected via UC-08. */
                }
            }
            then action checkCoverage {
                ref part performer_system :> system;
            }
            then action recordApprovals {
                ref part performer_system :> system;
                action altAgentApproval {
                    ref part performer_system :> system;
                    doc /* An approval attributed to the AI agent is rejected. */
                }
            }
            then action openGate {
                ref part performer_system :> system;
            }
        }
    }

    use case <'UC-07'> CheckCoverage {
        doc /* Anyone runs validation and coverage checks locally or in CI. */
        subject system : ProjectSystem;
        actor user : Stakeholder;
        objective { doc /* Reproducible validation and coverage report. Precondition: workspace checked out. Postcondition: report with gaps, exit status for CI. */ }

        action main {
            action startCheck {
                ref part performer_user :> user;
            }
            then action validateModel {
                ref part performer_system :> system;
            }
            then action computeCoverage {
                ref part performer_system :> system;
            }
            then action executeSpecs {
                ref part performer_system :> system;
                action altNonDeterministic {
                    ref part performer_system :> system;
                    doc /* Two runs on identical input differ; the check fails and reports the difference. */
                }
            }
            then action publishReport {
                ref part performer_system :> system;
            }
            then action readReport {
                ref part performer_user :> user;
            }
        }
    }

    use case <'UC-08'> ChangeApprovedBaseline {
        doc /* A change to approved content triggers impact analysis and re-approval. */
        subject system : ProjectSystem;
        actor requester : Stakeholder;
        actor ai : AiAgent { doc /* May propose changes on a branch only; marked as AI-authored. */ }
        actor reviewers : Stakeholder[1..*];
        objective { doc /* Controlled change with re-approval. Precondition: an approved baseline exists. Postcondition: affected gates re-approved and open again with a change record, or change rejected. */ }

        action main {
            action requestChange {
                ref part performer_requester :> requester;
            }
            then action analyseImpact {
                ref part performer_system :> system;
            }
            then action proposeChange {
                ref part performer_requester :> requester;
                action altAgentWriteDenied {
                    ref part performer_system :> system;
                    doc /* Direct agent write to the baseline is denied and logged. */
                }
            }
            then action reviewChange {
                ref part performer_reviewers :> reviewers;
            }
            then action resetApprovals {
                ref part performer_system :> system;
            }
            then action recordApprovals {
                ref part performer_system :> system;
            }
            then action openGate {
                ref part performer_system :> system;
            }
        }
    }

    use case <'UC-09'> ReviewSecurityConstraints {
        doc /* Information security reviews the security constraints and their traceability. */
        subject system : ProjectSystem;
        actor securityReviewer : Stakeholder;
        objective { doc /* Security constraints reviewed and approved or findings raised. Precondition: model draft exists. Postcondition: decision logged. */ }

        action main {
            action listSecurityRequirements {
                ref part performer_system :> system;
            }
            then action showTraceAndCoverage {
                ref part performer_system :> system;
            }
            then action assessConstraints {
                ref part performer_securityReviewer :> securityReviewer;
            }
            then action raiseFindings {
                ref part performer_securityReviewer :> securityReviewer;
            }
            then action recordApprovals {
                ref part performer_system :> system;
            }
        }
    }

    use case <'UC-10'> AuditHistory {
        doc /* Quality management inspects who approved what, when, on which baseline. */
        subject system : ProjectSystem;
        actor auditor : Stakeholder;
        objective { doc /* Verifiable evidence of approvals, changes and test results per baseline. Precondition: baselines exist. Postcondition: audit findings recorded. */ }

        action main {
            action selectBaseline {
                ref part performer_auditor :> auditor;
            }
            then action retrieveBaselines {
                ref part performer_system :> system;
            }
            then action verifyIntegrity {
                ref part performer_system :> system;
                action altIntegrityFailure {
                    ref part performer_system :> system;
                    doc /* Signature or hash check fails; reported as a security finding. */
                }
            }
            then action showApprovalsAndChanges {
                ref part performer_system :> system;
            }
            then action inspectEvidence {
                ref part performer_auditor :> auditor;
            }
        }
    }

    use case <'UC-11'> VerifyTraceability {
        doc /* Any stakeholder verifies traceability at a chosen stage (needs, model, specification) and before gates G1 to G4. */
        subject system : ProjectSystem;
        actor verifier : Stakeholder;
        actor ai : AiAgent { doc /* May run the check and suggest fixes on a branch; cannot grant waivers. */ }
        objective { doc /* Evidence that traces are complete and current for the chosen stage. Precondition: workspace with the stage artifacts. Postcondition: trace report with gaps, waivers and result per gate. */ }

        action main {
            action chooseStage {
                ref part performer_verifier :> verifier;
            }
            then action selectScope {
                ref part performer_system :> system;
            }
            then action checkLinks {
                ref part performer_system :> system;
                action altDanglingReference {
                    ref part performer_system :> system;
                    doc /* A link targets a removed or renamed element ID; reported as a stale reference and the gate stays closed. */
                }
            }
            then action listGaps {
                ref part performer_system :> system;
            }
            then action reviewTraceReport {
                ref part performer_verifier :> verifier;
            }
            then action decideOnGaps {
                ref part performer_verifier :> verifier;
            }
            then action applyWaivers {
                ref part performer_system :> system;
                action altWaiverInvalid {
                    ref part performer_system :> system;
                    doc /* A waiver lacks a human approver or rationale, or is attributed to the AI agent; it is rejected. */
                }
            }
            then action publishTraceReport {
                ref part performer_system :> system;
            }
        }
    }

    #Covers dependency 'UC-01 covers N-001' from ElicitRequirements to TurnRequirementsIntoDesign;
    #Covers dependency 'UC-02 covers N-001' from DraftModel to TurnRequirementsIntoDesign;
    #Covers dependency 'UC-03 covers N-002' from ReviewAndApproveModel to AgreeOnDesign;
    #Covers dependency 'UC-03 covers N-003' from ReviewAndApproveModel to DesignIncludesAllRequirementKinds;
    #Covers dependency 'UC-04 covers N-002' from ReviewModelWithAgent to AgreeOnDesign;
    #Covers dependency 'UC-05 covers N-004' from DraftSpecification to PreciselyTestableSpecification;
    #Covers dependency 'UC-06 covers N-004' from ReviewAndApproveSpecification to PreciselyTestableSpecification;
    #Covers dependency 'UC-07 covers N-005' from CheckCoverage to EndToEndTraceability;
    #Covers dependency 'UC-07 covers N-010' from CheckCoverage to ReproducibleChecks;
    #Covers dependency 'UC-08 covers N-007' from ChangeApprovedBaseline to HumanControlOfAi;
    #Covers dependency 'UC-09 covers N-003' from ReviewSecurityConstraints to DesignIncludesAllRequirementKinds;
    #Covers dependency 'UC-11 covers N-005' from VerifyTraceability to EndToEndTraceability;
    #Covers dependency 'UC-10 covers N-008' from AuditHistory to CertifiableWorkflow;
    #Covers dependency 'UC-02 covers N-006' from DraftModel to VisualAndTextualModel;
    #Covers dependency 'UC-02 covers N-009' from DraftModel to ToolAndLlmIndependence;

    #Exercises dependency 'UC-04 exercises SR-001' from ReviewModelWithAgent to SystemRequirements::QAndABeforeDrafting;
    #Exercises dependency 'UC-04 exercises SR-007' from ReviewModelWithAgent to SystemRequirements::DecisionLog;
    #Exercises dependency 'UC-05 exercises SR-003' from DraftSpecification to SystemRequirements::DraftSpecFromModel;
    #Exercises dependency 'UC-05 exercises SR-006' from DraftSpecification to SystemRequirements::ExecuteSpecs;
    #Exercises dependency 'UC-05 exercises SR-045' from DraftSpecification to SystemRequirements::AiContributionMarked;
    #Exercises dependency 'UC-06 exercises SR-006' from ReviewAndApproveSpecification to SystemRequirements::ExecuteSpecs;
    #Exercises dependency 'UC-06 exercises SR-008' from ReviewAndApproveSpecification to SystemRequirements::ApprovalGates;
    #Exercises dependency 'UC-06 exercises SR-031' from ReviewAndApproveSpecification to SystemRequirements::SegregationOfDuties;
    #Exercises dependency 'UC-07 exercises SR-004' from CheckCoverage to SystemRequirements::ValidateModel;
    #Exercises dependency 'UC-07 exercises SR-018' from CheckCoverage to SystemRequirements::NoUnexecutedImplementation;
    #Exercises dependency 'UC-07 exercises SR-005' from CheckCoverage to SystemRequirements::CoverageReport;
    #Exercises dependency 'UC-03 exercises SR-015' from ReviewAndApproveModel to SystemRequirements::TraceGateEnforcement;
    #Exercises dependency 'UC-06 exercises SR-015' from ReviewAndApproveSpecification to SystemRequirements::TraceGateEnforcement;
    #Exercises dependency 'UC-07 exercises SR-021' from CheckCoverage to SystemRequirements::CiReproducible;
    #Exercises dependency 'UC-08 exercises SR-010' from ChangeApprovedBaseline to SystemRequirements::ChangeImpactAnalysis;
    #Exercises dependency 'UC-08 exercises SR-012' from ChangeApprovedBaseline to SystemRequirements::ApprovalReset;
    #Exercises dependency 'UC-08 exercises SR-030' from ChangeApprovedBaseline to SystemRequirements::ChangeRecords;
    #Exercises dependency 'UC-08 exercises SR-040' from ChangeApprovedBaseline to SystemRequirements::NoAgentWriteToBaseline;
    #Exercises dependency 'UC-09 exercises SR-005' from ReviewSecurityConstraints to SystemRequirements::CoverageReport;
    #Exercises dependency 'UC-10 exercises SR-020' from AuditHistory to SystemRequirements::OpenFormats;
    #Exercises dependency 'UC-10 exercises SR-030' from AuditHistory to SystemRequirements::ChangeRecords;
    #Exercises dependency 'UC-10 exercises SR-032' from AuditHistory to SystemRequirements::RequirementsToTestEvidence;
    #Exercises dependency 'UC-10 exercises SR-041' from AuditHistory to SystemRequirements::TamperEvidentBaselines;

    #Exercises dependency 'UC-11 exercises SR-022' from VerifyTraceability to SystemRequirements::UnambiguousIds;
    #Exercises dependency 'UC-11 exercises SR-013' from VerifyTraceability to SystemRequirements::ModelTraceCompleteness;
    #Exercises dependency 'UC-11 exercises SR-014' from VerifyTraceability to SystemRequirements::SpecTraceCompleteness;
    #Exercises dependency 'UC-11 exercises SR-015' from VerifyTraceability to SystemRequirements::TraceGateEnforcement;
    #Exercises dependency 'UC-11 exercises SR-016' from VerifyTraceability to SystemRequirements::TraceQuery;
    #Exercises dependency 'UC-11 exercises SR-017' from VerifyTraceability to SystemRequirements::RequirementSourceTraceability;
    #Exercises dependency 'UC-11 exercises SR-031' from VerifyTraceability to SystemRequirements::SegregationOfDuties;
}
