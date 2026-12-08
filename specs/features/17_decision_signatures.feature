# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Signed decision log entries
  A decision recorded after an out-of-band confirmation carries the signed confirmation, so that a reviewer can check later that a human accepted exactly this entry.

  Background:
    Given a project workspace
    And the decision log holds an unsigned entry from before signatures existed

  @SR-007 @SR-030 @DR-044
  Scenario: A confirmed decision stores its signature and verifies
    When a registered human confirms a decision out-of-band and the agent records it
    Then the entry stores the confirming principal and the confirmation signature
    And the decision verification reports the confirmed entry as signed and the earlier ones as legacy without problems

  @SR-007 @SR-030 @DR-044
  Scenario: A changed entry no longer verifies
    Given a registered human confirmed and the agent recorded a decision
    When the signed entry is edited afterwards
    Then the decision verification reports the entry as invalid
    And the decision verification command exits with an error

  @SR-007 @SR-030 @DR-044
  Scenario: Entries without confirmation after the first signed entry are reported
    Given a registered human confirmed and the agent recorded a decision
    When the agent records a decision that was confirmed without a signature
    Then the decision verification reports the unsigned entry as a problem

  @SR-007 @SR-030 @DR-044
  Scenario Outline: A gate that enables the decision signature option follows the verification
    Given a registered human confirmed and the agent recorded a decision
    And the agent has recorded a decision that was confirmed without a signature
    And the gate "G2" has the decision signature option <option>
    When the gate "G2" is evaluated
    Then the evaluation <mention> the decision log

    Examples:
      | option   | mention          |
      | enabled  | mention          |
      | disabled | do not mention   |
