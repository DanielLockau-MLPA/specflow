# SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
# SPDX-License-Identifier: MIT

Feature: SysON round trip for graphical model review
  The model files can be uploaded into SysON for review and downloaded again as text. The download is only compared with the model; it never overwrites it.

  @SR-009 @DR-047
  Scenario: The capability check passes against a SysON server that offers the needed API
    Given a SysON server that offers the upload and project mutations
    When the SysON capability check is run
    Then the capability check succeeds

  @SR-009 @DR-047
  Scenario: The capability check fails when the server lacks a needed mutation
    Given a SysON server without the upload mutation
    When the SysON capability check is run
    Then the capability check fails and names the missing mutation

  @SR-009 @DR-047
  Scenario: An unreachable SysON server produces a clear error
    Given no SysON server is running
    And a model with two files
    When model files are pushed to SysON
    Then the command reports that SysON is not reachable

  @SR-009 @DR-047
  Scenario: Push uploads every model file into a new project
    Given a SysON server without the project
    And a model with two files
    When model files are pushed to SysON
    Then both model files were uploaded to SysON

  @SR-009 @DR-047
  Scenario: Push does not replace an existing project unless asked
    Given a SysON server that already has the project
    And a model with two files
    When model files are pushed to SysON
    Then the command refuses and mentions the replace option
    And nothing was uploaded to SysON

  @SR-009 @DR-047
  Scenario: Push replaces an existing project on request
    Given a SysON server that already has the project
    And a model with two files
    When model files are pushed to SysON with the replace option
    Then the old project was deleted and both model files were uploaded to SysON

  @SR-009 @DR-047 @DR-046
  Scenario: A pulled project is written to a scratch directory and compared with the model
    Given a SysON server that holds the project with a changed documentation text
    And a model with two files
    When the project is pulled from SysON into a scratch directory
    And the difference report is requested for the scratch directory
    Then the report lists the changed documentation text
    And the model files are unchanged

  @SR-009 @DR-047 @SR-040
  Scenario: Pull refuses to write into the model directory
    Given a SysON server that holds the project with a changed documentation text
    And a model with two files
    When the project is pulled from SysON into the model directory
    Then the pull refuses because the path is gated

  @SR-009 @DR-048
  Scenario: Push adds a default view set and creates a representation for each view
    Given a SysON server without the project
    And a model with a needs file and a use case file
    When model files are pushed to SysON
    Then a generated view file exposing the model elements was uploaded last and a table view got a requirements table

  @SR-009 @DR-048
  Scenario: Push can skip the default views
    Given a SysON server without the project
    And a model with a needs file and a use case file
    When model files are pushed to SysON without default views
    Then only the model files were uploaded and no diagram was created
