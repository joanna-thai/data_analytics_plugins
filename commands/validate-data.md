---
description: Audit data quality and reconcile a table, file or analysis output before trusting it
argument-hint: "<table | file | dbt model | analysis output>"
---

Validate: $ARGUMENTS

Delegate to the `data-quality-auditor` agent (uses the `data-quality` skill).
Cover completeness, uniqueness on the grain, validity, consistency, timeliness and
reconciliation against an independent source where possible. Return the audit table
with severities and propose durable checks (dbt tests / Great Expectations / pandera /
the skill's `dq_check.py` JSON config). Don't modify data.
