# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Proposal review support and confirmation channel diagnostics
  Agents see what their proposals contain, record decisions together with the change they explain, and learn why a confirmation did not arrive.

  Background:
    Given a project workspace

  @SR-040 @DR-032
  Scenario: An unanswered confirmation names the missing confirmation terminal
    When a confirmation request expires while no confirmation terminal has been running
    Then the call fails because the confirmation channel is not reachable
    And the error names the command that starts the confirmation terminal

  @SR-040 @DR-032
  Scenario: An unanswered confirmation with a running terminal is a plain timeout
    When a confirmation request expires while a confirmation terminal is running
    Then the call fails because no signed human answer arrived
    And the error does not claim that the channel is unreachable

  @SR-040 @DR-021
  Scenario: A decision is recorded on the proposal branch it explains
    Given a proposal branch "proposal/with-decision" that adds the element "SR-900"
    When the agent records a decision affecting "SR-900" on the branch "proposal/with-decision"
    Then the entry is committed to that branch and not to the working tree
    And repeating the request returns the same decision ID

  @SR-040 @DR-021
  Scenario: A decision on a branch cites only elements the branch or the model contains
    Given a proposal branch "proposal/with-decision" that adds the element "SR-900"
    When the agent records a decision affecting "SR-900" without naming the branch
    Then the decision is rejected as citing an unknown element
    When the agent records a decision on the branch "proposal/missing"
    Then the decision is rejected because the branch does not exist

  @SR-040 @DR-021
  Scenario: Decision IDs stay unique between a proposal branch and the working tree
    Given a proposal branch "proposal/with-decision" that adds the element "SR-900"
    And the agent has recorded a decision in the working tree
    When the agent records a decision on the branch "proposal/with-decision"
    Then the new decision ID differs from the one in the working tree

  @SR-016 @DR-021
  Scenario: A decision that cites an element missing from the model is reported
    Given a decision log entry citing the element "SR-777" that the model does not contain
    When the reference stage of the trace check runs
    Then the report lists the dangling decision reference "DL-001:SR-777"

  @SR-040 @DR-003
  Scenario: Open proposals and their diffs can be listed and read
    Given a proposal branch "proposal/reviewed" that adds the element "SR-901"
    When the agent lists the proposals
    Then "proposal/reviewed" is listed as unmerged with its changed file
    When the agent reads the diff of "proposal/reviewed"
    Then the diff shows the added element
    And reading the diff of a branch outside proposal/ is refused

  @SR-040 @DR-003
  Scenario: A proposal reports only the trace violations it introduces
    Given the model has a trace gap before the proposal
    When the agent proposes a wording change of "SR-004" on the branch "proposal/stage-aware"
    Then the proposal trace report names the stage "model"
    And the report counts the existing gap as pre-existing and no violation as introduced
    And the proposal is not blocked by the gap

  @SR-016 @DR-003
  Scenario: An element of a proposal branch can be traced before the merge
    Given a proposal branch "proposal/reviewed" that adds the element "SR-901"
    When the agent traces "SR-901" on the branch "proposal/reviewed"
    Then the trace answer names the element
    And the same trace without the branch rejects the element as unknown

  @SR-016 @DR-003
  Scenario: A proposal branch is validated with the violations it introduces
    Given a proposal branch "proposal/reviewed" that adds the element "SR-901"
    When the agent validates the branch "proposal/reviewed"
    Then the validation report names the trace stage "model"
    And the validation report lists "SR-901" as an introduced violation
