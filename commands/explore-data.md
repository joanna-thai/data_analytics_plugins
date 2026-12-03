---
description: Explore an unfamiliar dataset, table or schema — grain, keys, joins, quality, first insights
argument-hint: "<file path | table | schema | topic>"
---

Explore: $ARGUMENTS

Use the `exploratory-data-analysis` skill.
- If several sources are involved, spawn one `data-explorer` agent per source in
  parallel, then merge their data maps.
- For files, run the profiler script first; for tables use the dialect's profiling
  queries (with partition filters / sampling).
- Produce: data map (grain, keys, coverage, join paths), quality flags, 3–5 notable
  patterns worth investigating, and suggested next questions. Keep raw sensitive values out.
