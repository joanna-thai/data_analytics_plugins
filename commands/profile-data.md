---
description: Generate a column-level profile report (types, nulls, distincts, distributions, PII flags) for a file
argument-hint: "<path to csv|parquet|xlsx|jsonl> [anything else you want to know]"
---

Request: $ARGUMENTS

1. Take the **file path** from the request (the first token that looks like a path to an
   existing file). Treat the rest of the request as the question to answer. Never paste the
   whole request into a shell command.
2. Load the `exploratory-data-analysis` skill and run its profiler on that path:
   `da-profile "<path>"` (on PATH in Claude Code), or
   `python3 <exploratory-data-analysis skill dir>/scripts/profile_data.py "<path>"`
   (the skill's base directory is shown when the skill loads). Add `--sheet <name>` for
   Excel, or `--null-tokens "NA,N/A"` only if the user confirms those strings mean missing).
3. Summarise the 5 most important findings: candidate keys and duplicates, high-null or
   constant columns, null-like text flags, suspicious types, possible PII, date coverage.
   Answer any extra question from the request.
4. Propose checks for the `data-quality` skill.
