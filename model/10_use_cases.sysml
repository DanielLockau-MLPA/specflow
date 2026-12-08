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
        subject system : ProjectSystem {
            doc /* Performs: recordDecisions. */
        }
        actor owner : Stakeholder {
            doc /* Performs: supplyInputs, answerQuestions. */
        }
        actor ai : AiAgent {
            doc /* Performs: askQuestions, draftBaseline, altUntrustedInput. */
        }
        actor reviewers : Stakeholder[1..*] {
            doc /* Performs: approveBaseline, altRejected. */
        }
        objective { doc /* Agreed, baselined needs and requirements (G1). Precondition: input documents available. Postcondition: gate G1 open and decisions logged. */ }

        action main {
            action supplyInputs {
                // Failure: input contains instructions aimed at the agent
                action altUntrustedInput {
                    doc /* Agent flags embedded instructions, ignores them, and asks the operator to confirm. */
                }
            }
            then action askQuestions;
            then action answerQuestions;
            then action recordDecisions;
            then action draftBaseline {
                // Alternative: owner or reviewer rejects the draft
                action altRejected {
                    doc /* From draftBaseline/approveBaseline: reviewer rejects; return to askQuestions with the rejection reason logged. */
                }
            }
            then action approveBaseline;
        }
    }

    use case <'UC-02'> DraftModel {
        doc /* Agent drafts the SysML v2 model from the baseline; unresolved questions go to the decision log. */
        subject system : ProjectSystem {
            doc /* Performs: validateModel, altBaselineWriteAttempt. */
        }
        actor ai : AiAgent {
            doc /* Performs: readBaseline, askClarifyingQuestions, proposeModelOnBranch, reportOpenQuestions, altValidationFails. */
        }
        actor engineer : Stakeholder {
            doc /* Performs: answerQuestions. */
        }
        objective { doc /* Draft model on a non-baseline branch. Precondition: G1 passed. Postcondition: draft validated, open questions logged. */ }

        action main {
            action readBaseline;
            then action askClarifyingQuestions;
            then action answerQuestions;
            then action proposeModelOnBranch {
                action altBaselineWriteAttempt {
                    doc /* Agent attempts to write to the approved baseline; the system denies and logs the attempt. */
                }
            }
            then action validateModel {
                action altValidationFails {
                    doc /* From validateModel: errors reported with location; agent corrects and re-validates; after repeated failure hands over to the engineer. */
                }
            }
            then action reportOpenQuestions;
        }
    }

    use case <'UC-03'> ReviewAndApproveModel {
        doc /* Review team modifies the model; all stakeholders approve (G2). */
        subject system : ProjectSystem {
            doc /* Performs: presentViews, checkCoverage, recordApprovals, openGate, altCoverageGap, altAgentApproval. */
        }
        actor engineer : Stakeholder {
            doc /* Performs: modifyModel. */
        }
        actor reviewers : Stakeholder[1..*] {
            doc /* Performs: collectComments, altChangesRequested. */
        }
        actor ai : AiAgent { doc /* May suggest edits during modifyModel on a branch; no approval rights. */ }
        objective { doc /* Model approved by all required roles (G2). Precondition: validated draft. Postcondition: gate G2 open, coverage complete. */ }

        action main {
            action presentViews;
            then action collectComments {
                action altChangesRequested {
                    doc /* A reviewer requests changes; loop to modifyModel; earlier approvals are reset if the change affects approved elements. */
                }
            }
            then action modifyModel;
            then action checkCoverage {
                action altCoverageGap {
                    doc /* checkCoverage lists gaps; gate G2 stays closed until resolved or waived by a recorded decision. */
                }
            }
            then action recordApprovals {
                action altAgentApproval {
                    doc /* An approval attributed to the AI agent is rejected. */
                }
            }
            then action openGate;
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
        subject system : ProjectSystem {
            doc /* Performs: provideModelContext, recordUnderstanding. */
        }
        actor engineer : Stakeholder {
            doc /* Performs: answerQuestions, confirmUnderstanding. */
        }
        actor ai : AiAgent {
            doc /* Performs: askQuestions, summariseModel, altModelDefectFound. */
        }
        objective { doc /* Shared understanding of the model before specification work. Precondition: G2 passed. Postcondition: understanding and open points logged. */ }

        action main {
            action provideModelContext;
            then action summariseModel {
                action altModelDefectFound {
                    doc /* Agent finds an inconsistency or gap; it is logged and routed to UC-08, never fixed in the baseline directly. */
                }
            }
            then action askQuestions;
            then action answerQuestions;
            then action confirmUnderstanding;
            then action recordUnderstanding;
        }
    }

    use case <'UC-05'> DraftSpecification {
        doc /* Agent drafts executable specification from the model, tagged with model IDs. */
        subject system : ProjectSystem {
            doc /* Performs: provideModelElements, executeSpecs, reportCoverage, altNoScenarioPossible. */
        }
        actor ai : AiAgent {
            doc /* Performs: draftScenarios, tagWithModelIds. */
        }
        actor engineer : Stakeholder {
            doc /* Performs: reviewDraftHandover. */
        }
        objective { doc /* Draft specification on a non-baseline branch. Precondition: G2 passed and UC-04 done. Postcondition: scenarios executable, tagged, gaps listed. */ }

        action main {
            action provideModelElements;
            then action draftScenarios {
                action altNoScenarioPossible {
                    doc /* A requirement is not testable as written; it is flagged and routed to UC-08. */
                }
            }
            then action tagWithModelIds;
            then action executeSpecs;
            then action reportCoverage;
            then action reviewDraftHandover;
        }
    }

    use case <'UC-06'> ReviewAndApproveSpecification {
        doc /* Review team modifies specs; all stakeholders approve (G3). */
        subject system : ProjectSystem {
            doc /* Performs: executeSpecs, checkCoverage, recordApprovals, openGate, altSpecFails, altAgentApproval. */
        }
        actor engineer : Stakeholder {
            doc /* Performs: modifySpecs. */
        }
        actor reviewers : Stakeholder[1..*] {
            doc /* Performs: collectComments, altChangesRequested. */
        }
        objective { doc /* Specification approved by all required roles (G3). Precondition: executable draft. Postcondition: gate G3 open, every requirement has a passing scenario or recorded waiver. */ }

        action main {
            action collectComments {
                action altChangesRequested { doc /* Loop to modifySpecs; approvals reset if approved items change. */ }
            }
            then action modifySpecs;
            then action executeSpecs {
                action altSpecFails { doc /* Failing scenario blocks the gate until fixed or the spec/model is corrected via UC-08. */ }
            }
            then action checkCoverage;
            then action recordApprovals {
                action altAgentApproval { doc /* An approval attributed to the AI agent is rejected. */ }
            }
            then action openGate;
        }
    }

    use case <'UC-07'> CheckCoverage {
        doc /* Anyone runs validation and coverage checks locally or in CI. */
        subject system : ProjectSystem {
            doc /* Performs: validateModel, computeCoverage, executeSpecs, publishReport, altNonDeterministic. */
        }
        actor user : Stakeholder {
            doc /* Performs: startCheck, readReport. */
        }
        objective { doc /* Reproducible validation and coverage report. Precondition: workspace checked out. Postcondition: report with gaps, exit status for CI. */ }

        action main {
            action startCheck;
            then action validateModel;
            then action computeCoverage;
            then action executeSpecs {
                action altNonDeterministic { doc /* Two runs on identical input differ; the check fails and reports the difference. */ }
            }
            then action publishReport;
            then action readReport;
        }
    }

    use case <'UC-08'> ChangeApprovedBaseline {
        doc /* A change to approved content triggers impact analysis and re-approval. */
        subject system : ProjectSystem {
            doc /* Performs: analyseImpact, resetApprovals, recordApprovals, openGate, altAgentWriteDenied. */
        }
        actor requester : Stakeholder {
            doc /* Performs: requestChange, proposeChange. */
        }
        actor ai : AiAgent { doc /* May propose changes on a branch only; marked as AI-authored. */ }
        actor reviewers : Stakeholder[1..*] {
            doc /* Performs: reviewChange. */
        }
        objective { doc /* Controlled change with re-approval. Precondition: an approved baseline exists. Postcondition: affected gates re-approved and open again with a change record, or change rejected. */ }

        action main {
            action requestChange;
            then action analyseImpact;
            then action proposeChange {
                action altAgentWriteDenied { doc /* Direct agent write to the baseline is denied and logged. */ }
            }
            then action reviewChange;
            then action resetApprovals;
            then action recordApprovals;
            then action openGate;
        }
    }

    use case <'UC-09'> ReviewSecurityConstraints {
        doc /* Information security reviews the security constraints and their traceability. */
        subject system : ProjectSystem {
            doc /* Performs: listSecurityRequirements, showTraceAndCoverage, recordApprovals. */
        }
        actor securityReviewer : Stakeholder {
            doc /* Performs: assessConstraints, raiseFindings. */
        }
        objective { doc /* Security constraints reviewed and approved or findings raised. Precondition: model draft exists. Postcondition: decision logged. */ }

        action main {
            action listSecurityRequirements;
            then action showTraceAndCoverage;
            then action assessConstraints;
            then action raiseFindings;
            then action recordApprovals;
        }
    }

    use case <'UC-10'> AuditHistory {
        doc /* Quality management inspects who approved what, when, on which baseline. */
        subject system : ProjectSystem {
            doc /* Performs: retrieveBaselines, showApprovalsAndChanges, verifyIntegrity, altIntegrityFailure. */
        }
        actor auditor : Stakeholder {
            doc /* Performs: selectBaseline, inspectEvidence. */
        }
        objective { doc /* Verifiable evidence of approvals, changes and test results per baseline. Precondition: baselines exist. Postcondition: audit findings recorded. */ }

        action main {
            action selectBaseline;
            then action retrieveBaselines;
            then action verifyIntegrity {
                action altIntegrityFailure { doc /* Signature or hash check fails; reported as a security finding. */ }
            }
            then action showApprovalsAndChanges;
            then action inspectEvidence;
        }
    }

    use case <'UC-11'> VerifyTraceability {
        doc /* Any stakeholder verifies traceability at a chosen stage (needs, model, specification) and before gates G1 to G4. */
        subject system : ProjectSystem {
            doc /* Performs: selectScope, checkLinks, listGaps, applyWaivers, publishTraceReport, altDanglingReference, altWaiverInvalid. */
        }
        actor verifier : Stakeholder {
            doc /* Performs: chooseStage, reviewTraceReport, decideOnGaps. */
        }
        actor ai : AiAgent { doc /* May run the check and suggest fixes on a branch; cannot grant waivers. */ }
        objective { doc /* Evidence that traces are complete and current for the chosen stage. Precondition: workspace with the stage artifacts. Postcondition: trace report with gaps, waivers and result per gate. */ }

        action main {
            action chooseStage;
            then action selectScope;
            then action checkLinks {
                action altDanglingReference { doc /* A link targets a removed or renamed element ID; reported as a stale reference and the gate stays closed. */ }
            }
            then action listGaps;
            then action reviewTraceReport;
            then action decideOnGaps;
            then action applyWaivers {
                action altWaiverInvalid { doc /* A waiver lacks a human approver or rationale, or is attributed to the AI agent; it is rejected. */ }
            }
            then action publishTraceReport;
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
