---
description: Turn a business question into correct, validated SQL in the project's dialect
argument-hint: "<business question>"
---

Question: $ARGUMENTS

Use the `sql-analysis` skill (dialect from DATA_CONTEXT.md).
1. Restate output grain, measures, filters, time window and time zone; state assumptions.
2. Find the right tables (dbt marts first, then staging, then raw). If they're unfamiliar,
   delegate a quick map to the `data-explorer` agent.
3. Write the query with named CTEs; check join cardinality and NULL handling.
4. If a connection/MCP tool is available, run it on a small window, sanity-check totals
   and grain uniqueness, then run fully. Otherwise give me the SQL plus the validation
   queries to run.
5. Return: SQL, result summary (or expected shape), assumptions, validation done.
For complex logic, delegate to the `sql-expert` agent.
