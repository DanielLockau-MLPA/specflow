# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Use case pattern without unnamed usages
  Use cases name their performers in documentation and nest alternative flows in the step where they branch, so that model viewers show no unnamed elements.

  @SR-004 @DR-045
  Scenario: Validation warns about perform statements in a use case
    Given a use case that contains perform statements
    When the model is checked for unnamed usages
    Then one warning per perform statement names the use case

  @SR-004 @DR-045
  Scenario: Migration names the performers in the documentation and nests the alternative flow
    Given a use case that contains perform statements
    When the use case is migrated
    Then the use case contains no perform statement
    And the performers are named in the documentation of the actor
    And the alternative flow is nested in the step that its documentation names
    And checking the migrated use case reports no unnamed usage

  @SR-004 @DR-045
  Scenario: Migration lists alternative flows without a known branching step and is repeatable
    Given a use case that contains perform statements
    When the use case is migrated
    Then the alternative flow without a named step is listed and stays where it was
    And migrating the result again changes nothing

  @SR-004 @DR-045
  Scenario: Migration aborts when an action name would change
    Given a workspace model with a use case that contains perform statements
    When the migration renames an action
    Then the migration aborts because action names changed

  @SR-004 @DR-045
  Scenario: Migration puts named performer references inside the performed steps
    Given a use case that contains perform statements
    When the use case is migrated with named performer references
    Then each performed step holds a named reference to its performer
    And the performer documentation is gone from the actors
    And checking the migrated use case reports no unnamed usage
    And migrating the result again with named performer references changes nothing

  @SR-004 @DR-045
  Scenario: Validation warns about a performer reference to an unknown name
    Given a use case with a performer reference to a name that is neither subject nor actor
    When the model is checked for unknown performers
    Then one warning names the unknown performer and the use case
