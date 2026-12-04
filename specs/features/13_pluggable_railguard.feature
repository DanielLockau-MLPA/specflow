# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: Pluggable railguard providers
  The function inventory and the function trace come from providers, so that projects in other languages and on other targets can use the railguard.

  @SR-018 @DR-038
  Scenario: Without configuration the built-in Python providers are used
    Given a project without railguard provider configuration
    Then the inventory is the one of the built-in Python provider
    And the trace is read from the trace directory of the run

  @SR-018 @DR-036 @DR-038
  Scenario: Configured providers supply the inventory and an incomplete trace
    Given a project whose railguard providers report the functions "x" and "y" and a trace that entered only "x"
    And the trace provider states that its trace is incomplete
    When the railguard check is evaluated with the configured providers
    Then the trace is recorded as incomplete
    And the check fails
    And the report names "y" as never executed
    And the report notes that the trace is incomplete

  @SR-018 @DR-038
  Scenario Outline: A provider that fails or answers wrongly is an error
    Given a project with a railguard inventory provider that <behaviour>
    When the railguard inventory is requested
    Then the provider is refused with a message about <reason>

    Examples:
      | behaviour                      | reason          |
      | prints text instead of JSON    | JSON            |
      | prints another schema version  | schema          |
      | prints a non-text function key | list of strings |
      | exits with an error            | exit code       |
      | is not an installed program    | could not run   |

  @SR-018 @DR-038
  Scenario: A configuration that is not an argument list is refused
    Given a project whose provider command is a single shell string
    When the railguard configuration is loaded
    Then the configuration is refused as not being an argument list

  @SR-018 @DR-037 @DR-038
  Scenario: A failing provider keeps the implementation gate closed
    Given a project workspace
    And the railguard inventory provider of the project fails
    When I evaluate gate "G4" on the recorded run
    Then the failed provider is reported as a gate problem
