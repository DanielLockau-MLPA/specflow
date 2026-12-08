# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Guarded model access for agents
  Proposals cannot hand out IDs twice, agents can ask for the impact of a change, and every tool that returns model or spec content honours the confidentiality exclusions.

  Background:
    Given a project workspace

  @SR-022 @DR-028
  Scenario: A proposal cannot declare an ID that another proposal branch already uses
    Given a proposal branch "proposal/first" that adds the element "SR-901"
    When a proposal on the branch "proposal/second" declares the ID "SR-901"
    Then the proposal is refused because the ID is already used
    And nothing was committed on that branch

  @SR-022 @DR-028
  Scenario: A proposal cannot reuse an ID that was deleted from the model
    Given the element "SR-902" was added to the model and deleted again
    When a proposal on the branch "proposal/reuse" declares the ID "SR-902"
    Then the proposal is refused because the ID is already used
    And nothing was committed on that branch

  @SR-022 @DR-028
  Scenario: A proposal cannot declare an ID outside the scheme
    When a proposal on the branch "proposal/scheme" declares the ID "REQ-1"
    Then the proposal is refused because the ID does not follow the scheme
    And nothing was committed on that branch

  @SR-022 @DR-028
  Scenario: A proposal may declare a new unused ID
    When a proposal on the branch "proposal/fresh" declares the ID "SR-903"
    Then the proposal is accepted as a draft commit

  @SR-010 @DR-017
  Scenario Outline: Agents read the impact of a change through the MCP servers
    When the agent calls the impact tool of the <server> server for "SR-004"
    Then the impact result names downstream elements, scenarios and gates for re-approval

    Examples:
      | server |
      | model  |
      | spec   |

  @SR-010 @DR-017
  Scenario: The impact of an unknown element is refused
    When the agent calls the impact tool of the model server for "SR-999"
    Then the impact request is refused as an unknown element

  @SR-044 @DR-025
  Scenario: Excluded elements are hidden from the element tools
    Given the exclusion list contains the path "model/20_system_requirements"
    When the agent reads, lists and searches the element "SR-004" through the model server
    Then the read is refused by the confidentiality rule
    And neither the list nor the search contains that element

  @SR-044 @DR-025
  Scenario: Excluded feature files are hidden from the spec listing
    Given the exclusion list contains the path "specs/features/04_trace"
    When the agent lists the specs through the spec server
    Then no scenario of the feature file "04_trace.feature" is listed
