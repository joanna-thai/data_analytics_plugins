---
description: Diagnose and speed up a slow or expensive SQL query
argument-hint: "<path to .sql file | pasted query>"
---

Optimize: $ARGUMENTS

Use the `sql-performance` skill with the project's warehouse. Delegate to the
`sql-expert` agent if the query is large.
1. Get the plan (`EXPLAIN` / query profile / BigQuery dry-run bytes) if a connection exists.
2. Identify the top cost drivers (full scans, missing partition pruning, exploding joins,
   spills, repeated subqueries, `SELECT *`, non-sargable predicates).
3. Rewrite, keeping results identical — prove it with a row-count + checksum comparison.
4. Report before/after (time, bytes scanned, credits) and any modelling change
   (clustering, materialization, incremental model) worth proposing.
