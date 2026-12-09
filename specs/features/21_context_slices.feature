# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Bounded context slices for focused work
  An agent or a human can ask for the connected neighbourhood of one element instead of reading the whole model. The slice is computed from the model on demand, is bounded in size and honours the confidentiality exclusions.

  Background:
    Given a project workspace

  @SR-016 @SR-010
  Scenario Outline: The context of an element names its neighbours, scenarios and decisions
    When the agent calls the context tool of the <server> server for "SR-022" with depth 2
    Then the context result lists neighbours with their relation and distance
    And the context result lists the scenarios tagged with the slice
    And the context result is marked as bounded

    Examples:
      | server |
      | model  |
      | spec   |

  @SR-016
  Scenario: The depth of a slice is limited
    When the agent calls the context tool of the model server for "SR-022" with depth 9
    Then the context result reports depth 3

  @SR-016
  Scenario: The context of an unknown element is refused
    When the agent calls the context tool of the model server for "SR-999" with depth 1
    Then the context request is refused as an unknown element

  @SR-044 @DR-025
  Scenario: Excluded neighbours are left out of the slice
    Given the exclusion list contains the path "model/20_system_requirements"
    When the agent calls the context tool of the model server for "UC-11" with depth 1
    Then the context result contains no excluded element
    And the context result counts the elements hidden by the confidentiality rule

  @SR-016
  Scenario: The context command prints the slice
    When the context command is run for "SR-022"
    Then the printed slice starts with the element and lists its neighbours
