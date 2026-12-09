# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: SysON export normalisation and difference report
  Text exported from SysON is brought back to the repository form and compared with the model files. The comparison only reports; changes reach the model through a proposal.

  @SR-009 @DR-046
  Scenario: A step that SysON split into a reference and a definition is folded back
    Given a SysON export in which a step is split and tabs are used
    When the export is normalised with the syson command
    Then the step is a single "then action" statement
    And the indentation uses spaces only
    And normalising the result again changes nothing

  @SR-009 @DR-046
  Scenario: An export that only differs in SysON's notation is reported as identical
    Given a model file and its SysON export in the split notation
    When the difference report is requested with the syson command
    Then the report lists the file as identical
    And the command exits successfully

  @SR-009 @DR-046
  Scenario: Elements added in SysON are reported together with a diff
    Given a model file and a SysON export with an additional action
    When the difference report is requested with the syson command
    Then the report lists the additional action as added
    And the report contains a unified diff
    And the command exits with a failure status

  @SR-009 @DR-046 @SR-040
  Scenario: The normaliser refuses to write into the model directory
    Given a SysON export in which a step is split and tabs are used
    When the export is normalised into the model directory
    Then the normaliser refuses because the path is gated
