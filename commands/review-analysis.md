---
description: Skeptical QA review of an analysis, notebook, SQL, dashboard or report before sharing
argument-hint: "<path(s) or description>"
---

Review: $ARGUMENTS

Delegate to the `analysis-reviewer` agent. It must independently re-compute at least
the headline numbers and return the verdict (SHIP / SHIP AFTER FIXES / DO NOT SHIP)
with blocking and non-blocking issues, each with evidence and a fix.
