# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Standard trace notation and reference validation
  Trace links use standard SysML v2 notation and the model is validated with the SysML v2 reference implementation (OMG Pilot Implementation).

  @SR-013 @SR-016 @DR-043
  Scenario Outline: A link has the same meaning in both notations
    Given the link "<label>" from "<source>" to "<target>" written in the <notation> notation
    Then the tools read exactly the link "<label>" from "<source>" to "<target>"

    Examples:
      | notation         | label                | source | target |
      | plain dependency | SR-001 derives N-001 | Req    | Need   |
      | standard         | SR-001 derives N-001 | Req    | Need   |
      | plain dependency | UC-01 covers N-001   | Case   | Need   |
      | standard         | UC-01 covers N-001   | Case   | Need   |

  @SR-013 @SR-016 @DR-043
  Scenario: Migration keeps every link and is repeatable
    Given a model in the plain dependency notation with a derives link, a covers link and a link with an unknown verb
    When the model text is migrated
    Then the set of links is unchanged
    And the derives link is a derivation connection and the covers link is annotated
    And the link with the unknown verb stays a plain dependency
    And migrating the migrated text again changes nothing

  @SR-013 @DR-043
  Scenario: The project model needs no migration
    Given a project workspace
    When the project model is migrated
    Then no file changes

  @SR-004 @DR-041
  Scenario: Findings of the reference validator are mapped to file and line
    Given the model files "model/a.sysml" with 3 lines and "model/b.sysml" with 4 lines
    When the reference validator reports an error on line 5 of the combined text
    Then the finding names "model/b.sysml" line 2

  @SR-004 @DR-041
  Scenario: A kernel download with a wrong checksum is rejected
    Given a kernel download whose checksum differs from the pinned one
    When the reference validator is installed
    Then the installation fails with a checksum mismatch and nothing is unpacked

  @SR-015 @SR-021 @DR-042
  Scenario Outline: A gate with the pilot option fails closed
    Given a project workspace
    And the reference validator is in the state "<state>"
    When a gate with the pilot option is evaluated
    Then the pilot option yields <result>

    Examples:
      | state              | result     |
      | not installed      | a problem  |
      | reporting an error | a problem  |
      | reporting no error | no problem |

  @SR-021 @DR-042
  Scenario: The CI validates the model with the reference validator
    Given the reference validator is missing
    When the CI prepares the checks
    Then the CI installs the reference validator
    And the CI model validation step uses the reference validator
