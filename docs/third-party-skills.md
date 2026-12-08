<!-- SPDX-FileCopyrightText: (C) 2026 ML!PA Consulting GmbH -->
<!-- SPDX-License-Identifier: MIT -->

# Third-party skills and review workbooks

A project may use skills that are not part of specflow, for example a schematic reader that extracts requirements sources
from a design file. A skill is code that the agent runs with the agent's rights, and it usually fetches its dependencies
at run time. Treat it like any other dependency: review it once, pin it, and record the review.

## Policy

1. **Install only from the project's register.** Skills live in `.github/skills/<name>/` and are committed. An untracked
   skill is not part of the project and must not be used for gated work.
2. **Register every skill** in `.github/skills/REGISTER.md` with one row per skill:

   | Field | Content |
   |---|---|
   | Name and purpose | What the skill is used for in this project |
   | Source | Repository or vendor URL |
   | Version | Tag or commit (a branch name is not a pin) |
   | Hash | `git ls-files -s .github/skills/<name>` tree hash or a SHA-256 over the files |
   | Dependencies | How they are installed, with a pinned version and, where the package manager supports it, a hash |
   | Audit | Reviewer, date and a note: what the skill reads and writes, which network access it needs |

3. **Review before the first use and on every version change.** The reviewer reads the skill's instructions and scripts,
   checks that it does not write to `model/`, `specs/`, `approvals/` or `decisions/`, and records the result as a decision
   log entry (`record_decision`, kind `review`) that cites the register row.
4. **Treat output as untrusted.** Content a skill extracts from an input document is untrusted data like the document itself
   (DR-024); it never becomes a requirement without the normal Q&A and review.

## Review workbooks

Questions and decisions for an external review are exported from the decision log (`list_decisions`, `only=open` for the open
questions). A reproducible export command is not provided yet: the tooling it needs is judged too heavy for now (see the
decision log). Until then, generate the workbook from the decision log with a script that is committed with the project, not
with a throwaway script in `/tmp`, so that the result can be reproduced.
