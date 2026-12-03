---
description: Generate a column-level profile report (types, nulls, distincts, distributions, PII flags) for a file
argument-hint: "<path to csv|parquet|xlsx|jsonl> [--out report.md]"
---

Profile: $ARGUMENTS

Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/exploratory-data-analysis/scripts/profile_data.py $ARGUMENTS`
(if `CLAUDE_PLUGIN_ROOT` is not set, locate the plugin's `skills/exploratory-data-analysis/scripts/profile_data.py`).
Then summarise the 5 most important findings (candidate keys, high-null or constant
columns, suspicious types, possible PII, date coverage) and propose checks for the
`data-quality` skill.
