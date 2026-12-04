// SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH
// SPDX-License-Identifier: MIT

package TraceMetadata {
    doc /* Annotations that give the trace links their meaning. A link is a dependency whose name carries the
           relation ('UC-01 covers N-001'); the annotation makes the relation machine-readable for any SysML v2 tool.
           The relation derives is a standard derivation connection (RequirementDerivation) and needs no annotation. */

    metadata def Covers { :> annotatedElement : SysML::Dependency; doc /* A use case covers a need. */ }
    metadata def Exercises { :> annotatedElement : SysML::Dependency; doc /* A use case exercises a system requirement. */ }
    metadata def Cites { :> annotatedElement : SysML::Dependency; doc /* A need cites a requirement source. */ }
    metadata def RaisedBy { :> annotatedElement : SysML::Dependency; doc /* A requirement source was raised by a stakeholder. */ }
}
