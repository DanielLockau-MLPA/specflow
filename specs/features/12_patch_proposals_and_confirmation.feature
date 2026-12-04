# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Patch proposals, human confirmation shell and agent setup
  Agents change content through small, exact, validated proposals; the human decides in an interactive shell outside the agent session.

  Background:
    Given a project workspace

  @SR-040 @DR-003 @DR-004
  Scenario: A patch proposal commits exact edits of several files as one draft commit
    When the agent proposes a patch changing "SR-004" and "DR-002" on the branch "proposal/patch"
    Then the branch "proposal/patch" has one new commit marked as AI-authored draft
    And both edited elements carry the new text on that branch
    And the checked-out branch is unchanged

  @SR-040 @DR-003
  Scenario Outline: A patch proposal that cannot be applied exactly changes nothing
    When the agent proposes a patch whose search text <problem> on the branch "proposal/bad"
    Then the proposal is rejected
    And the branch "proposal/bad" does not exist

    Examples:
      | problem                 |
      | does not occur          |
      | occurs more than once   |
      | breaks the model syntax |

  @SR-004 @DR-002
  Scenario: A patch proposal reports trace violations it introduces
    When the agent proposes a patch removing the allocation of "DR-001" on the branch "proposal/gap"
    Then the proposal is committed with a validation report
    And the validation report lists the trace violation of "DR-001"

  @SR-040 @DR-003 @DR-035
  Scenario Outline: Approved baseline files can be patched only on an operator-unlocked branch
    Given gate "G2" is open
    And the operator <unlock> the branch "proposal/baseline"
    When the agent proposes a patch changing "SR-004" and "DR-002" on the branch "proposal/baseline"
    Then the proposal is <outcome>

    Examples:
      | unlock           | outcome                                           |
      | has not unlocked | rejected                                          |
      | has unlocked     | committed with the unlocked baseline files marked |

  @SR-040 @DR-003
  Scenario: An element edit is confined to the declaration of one element
    When the agent edits "SR-004" replacing text that occurs in "SR-004" on the branch "proposal/element"
    Then the proposal is committed with a validation report
    And only "SR-004" differs on the branch "proposal/element"
    When the agent edits "SR-004" replacing text that occurs in "DR-002" on the branch "proposal/element-2"
    Then the proposal is rejected

  @SR-016 @DR-008
  Scenario: Elements without any trace link are reported as orphans
    When I list the orphans of the model
    Then the orphans are reported by the library, by the model server and by the command line
    And the orphan report does not fail the build

  @SR-007 @DR-021
  Scenario: A recorded decision can be fetched by its request key
    When the agent records a decision with the request key "rk-1" and the human approves
    Then fetching the decision by "rk-1" returns the recorded entry
    And fetching the decision by "rk-unknown" returns "not found"

  @SR-007 @DR-021
  Scenario: A decision that supersedes an open question closes it
    When the agent records the open question "rk-open" and a decision "rk-closed" superseding it
    Then the open items of the model log no longer list the question
    And the current entries of the model log list the decision but not the question

  @SR-040 @SR-031 @DR-032
  Scenario Outline: The human decides a request with a signed answer
    Given a request waits for the human decision
    When the human signs "<decision>" with <key>
    Then the request is <outcome>

    Examples:
      | decision | key                    | outcome                 |
      | approve  | a key holding a role   | approved                |
      | deny     | a key holding a role   | declined                |
      | approve  | a key without any role | not answered by a human |

  @SR-040 @DR-032
  Scenario: A signed answer cannot be reused for another request or message
    Given a request waits for the human decision
    When the human signs "approve" with a key holding a role
    Then the signature is valid only for that request, message and decision

  @SR-040 @DR-032 @DR-035
  Scenario Outline: Without a client confirmation channel the confirmation mode decides
    Given a client that cannot ask the human
    When a state-changing call is confirmed in the mode "<mode>"
    Then <outcome>

    Examples:
      | mode    | outcome                                                            |
      | default | the confirmation is refused without creating a pending request     |
      | auto    | the confirmation waits for a signed human answer and then proceeds |
      | tty     | the confirmation is refused as an invalid confirmation mode        |

  @SR-040 @DR-032
  Scenario: The confirmation shell signs the decisions the human takes and leaves skipped requests pending
    Given three requests wait for the human decision
    When the human answers the shell with "approve", "skip" and "deny"
    Then the first request is signed as approved and the third as declined
    And the second request is shown but stays pending

  @SR-040 @DR-032
  Scenario: The confirmation shell never decides on its own and ignores expired requests
    Given only an expired request exists
    When the shell polls three times without a human present
    Then nobody is asked and no answer is signed

  @SR-040 @DR-032
  Scenario: The confirmation command refuses to run inside an agent session
    Given a request is pending
    When the confirmation command is started without an interactive terminal
    Then the command refuses to decide
    And listing the pending requests shows the request

  @SR-011 @SR-020
  Scenario: Agent instructions are installed for a project and the skill header is valid
    When the agent instructions are installed for a project
    Then the project has AGENTS.md and the specflow skill
    And the skill description is quoted so that the front matter stays valid
    And an existing file is kept unless the installation is forced

  @SR-011 @DR-030
  Scenario: The installer command reports what it wrote and needs a workspace
    When the installer command is run for a new project
    Then it reports the written files and succeeds
    When the installer command is run without a workspace
    Then it refuses with a usage error

  @SR-011 @DR-030
  Scenario: The workspace in use is named and a missing root is warned about
    When the tools are started with the workspace variable set
    Then the notice names the workspace
    When the tools are started without the workspace variable inside another repository
    Then the notice warns about the repository and names the variable to set
