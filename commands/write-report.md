---
description: Turn analysis results into an answer-first executive summary or report
argument-hint: "<analysis path / topic> [audience] [format: doc|slides|email]"
---

Report on: $ARGUMENTS

Use the `analysis-reporting` skill and its templates. Answer first (one sentence),
then 3 supporting findings with numbers, implications and recommended actions,
caveats proportional to risk, and a reproducibility appendix (queries, data dates).
Match the audience's vocabulary from DATA_CONTEXT.md. Run the `analysis-reviewer`
agent before finalising if the analysis hasn't been reviewed.
