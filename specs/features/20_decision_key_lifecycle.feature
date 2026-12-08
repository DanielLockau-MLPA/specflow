# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Signed decision entries survive key removal and rotation
  A decision entry is checked against the key its signer had registered when the entry was confirmed, so that removing or replacing a key later (for example when a team member leaves) does not invalidate legitimate history.

  Background:
    Given a project workspace
    And a registered human confirmed and the agent recorded a decision

  @SR-007 @SR-030 @DR-044
  Scenario: An entry stays valid after the signer's key is removed
    When the signer's public key is removed from the registered keys
    Then the decision verification reports the entry as signed without problems

  @SR-007 @SR-030 @DR-044
  Scenario: An entry stays valid after the signer's key is rotated
    When the signer's public key is replaced by a different key
    Then the decision verification reports the entry as signed without problems

  @SR-007 @SR-030 @DR-044
  Scenario: An entry naming a key that was never registered is rejected
    When the signed entry names a key fingerprint that was never registered
    Then the decision verification reports the entry as invalid

  @SR-007 @SR-030 @DR-044
  Scenario: A changed entry is still rejected after the key was removed
    When the signer's public key is removed from the registered keys
    And the signed entry is edited afterwards
    Then the decision verification reports the entry as invalid
