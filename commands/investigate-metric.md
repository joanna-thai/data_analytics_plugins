---
description: Root-cause deep dive — why did a metric change? Runs parallel hypothesis investigations
argument-hint: "<metric> <change, e.g. 'dropped 12% last week vs prior week'>"
---

Investigate: $ARGUMENTS

Use the `metric-investigation` skill.
1. Pin the metric definition (DATA_CONTEXT.md / `metrics-and-kpis`) and the exact periods.
2. Spawn in parallel:
   - `data-quality-auditor`: is the change a data artefact (freshness, duplicates,
     pipeline/definition/tracking changes)?
   - `metric-investigator`: driver-tree + mix/rate + contribution by segment.
   - `data-researcher` (only if external factors are plausible): seasonality norms,
     market events, platform changes — generic searches only, no internal data.
3. Merge into one answer: is it real, what explains it (quantified, ≥ 80% of change),
   what's unexplained, confidence, recommended actions.
4. Ask the `analysis-reviewer` agent to check the conclusion before presenting it.
