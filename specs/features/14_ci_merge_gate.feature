# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: CI merge gate
  A hosted pipeline re-runs the checks and evaluates the gates for every change under review, against a trust anchor the change cannot influence.

  @SR-041 @SR-031 @DR-039
  Scenario Outline: A change cannot weaken the gates it is evaluated by
    Given a change under review removes all required roles from gate "G3"
    When I evaluate gate "G3" with the trust anchor of <source>
    Then the gate <result>

    Examples:
      | source                  | result      |
      | the base revision       | is not open |
      | the change under review | opens       |

  @SR-041 @SR-031 @DR-039
  Scenario Outline: A change cannot register the key that approves it
    Given a change under review registers the unregistered key "mallory" with all roles
    And "mallory" approved gate "G1" as every required role
    When I evaluate gate "G1" with the trust anchor of <source>
    Then the gate <result>

    Examples:
      | source                  | result      |
      | the base revision       | is not open |
      | the change under review | opens       |

  @SR-041 @DR-039
  Scenario: Gate evaluation against a revision that does not exist is an error
    When the CI evaluates the gates against the base revision "no-such-revision"
    Then the CI stops with an error naming the revision

  @SR-041 @DR-039
  Scenario Outline: Approvals stay valid across a merge commit
    Given gate "G1" is open
    And a feature branch and the main line each advance, the branch changing <content>
    When the branch is joined to the main line by a merge commit
    And I evaluate gate "G1"
    Then the gate <result>

    Examples:
      | content                      | result      |
      | only files outside the scope | opens       |
      | an element inside the scope  | is not open |

  @SR-021 @SR-015 @DR-040
  Scenario Outline: Gates are required only for changes into a protected branch
    When the CI plans the jobs for a change into "<target>"
    Then the planned jobs are "<jobs>"

    Examples:
      | target       | jobs         |
      | main         | verify gates |
      | dl/feature-x | verify       |

  @SR-021 @DR-040
  Scenario: The verify job re-runs everything and the gates job runs the implementation gate with a spec run
    When the CI steps are listed
    Then the verify steps are "ruff pytest validate trace scenarios"
    And the scenario step starts a fresh run instead of reading the stored result
    And the CI gate steps are "G1 G2 G3 G4"
    And only the step of "G4" includes a spec run

  @SR-021 @DR-040
  Scenario: Every failing step is reported
    Given CI steps where "a" fails, "b" passes and "c" fails
    When the CI runs the steps
    Then the CI run fails
    And the report lists "a, c" as failed and "b" as passed

  @SR-021 @SR-041 @DR-040
  Scenario: The hosted pipeline is a thin wrapper with least privilege
    Given the hosted pipeline definition
    Then it is triggered by pull requests only and never by a trigger with write access to the repository
    And it grants read-only repository permissions and uses no secrets
    And every action it uses is pinned to a commit
    And every command it runs is the CI entry point or a dependency installation

  @SR-021 @DR-040
  Scenario: The branch and tag protection that the pipeline relies on is documented
    Given the CI documentation
    Then it requires the merge method "Merge" only
    And it names the required checks "verify" and "gates"
    And it names the protected tags "approval/*" and "waiver/*"
    And it names the trust anchor files read from the base revision
