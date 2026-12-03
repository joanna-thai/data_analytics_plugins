---
name: sql-analysis
description: >-
  Write correct, readable, dialect-aware analytical SQL for Snowflake, BigQuery,
  Databricks/Spark SQL, Redshift, Postgres, SQL Server/Fabric (T-SQL) and DuckDB.
  Covers grain-first thinking, CTE structure, join fan-out and duplicate checks,
  NULL semantics, window functions, dates and time zones, and proven patterns
  (cohorts, retention, funnels, sessionization, dedupe, gaps and islands, running
  totals, YoY, top-N per group, pivots, SCD2 as-of joins). Use when the user asks to
  write, fix, review, explain or translate a SQL query, count or aggregate data,
  join tables, compute a metric in SQL, or port SQL between warehouses.
---

# SQL analysis

Deliver a query that returns the right number at the right grain, is readable by
the next analyst, and runs in the project's dialect.

## Project context first

Read `DATA_CONTEXT.md` for `sql_dialect`, `warehouse`, naming conventions, metric
definitions and known gotchas (duplicate tables, partition columns, time zone).
If it is missing, infer the dialect from existing `.sql` files / dbt `profiles.yml`
and suggest running `/da-setup`. Never guess a metric definition that the
context file defines — use it verbatim.

## Workflow

1. **State the grain before writing anything.** One sentence: "one row per
   `customer_id` per `order_month`". Every CTE gets a grain comment.
2. **Inspect sources** (cheaply): column names/types, row counts, key uniqueness.
   ```sql
   -- is order_id unique? (any dialect)
   SELECT COUNT(*) AS n_rows, COUNT(DISTINCT order_id) AS n_keys FROM orders;
   ```
   Use `LIMIT`/sampling and partition filters; never `SELECT *` on large tables.
3. **Build with CTEs**, one transformation per CTE, top to bottom:
   `source CTEs (filter + select columns) → cleaned → joined → aggregated → final`.
4. **Check joins for fan-out**: compare row counts before/after every join, or
   assert the right-side key is unique (see Rules).
5. **Validate the result**: totals reconcile with a trusted number, no
   unexpected NULLs, date range is complete, spot-check 2–3 entities by hand.
6. **Lint / transpile** if helpful:
   `python3 <this-skill-dir>/scripts/sql_check.py query.sql --dialect snowflake`
   (`--transpile bigquery` converts dialects when `sqlglot` is installed).
7. **Explain** the result: grain, filters applied, assumptions, caveats.

## Rules

* **Grain discipline.** Aggregate to the join grain *before* joining two fact
  tables (orders × sessions joined on user → silent double counting).
* **Uniqueness assertion** for every dimension you join to:
  `SELECT key, COUNT(*) FROM dim GROUP BY key HAVING COUNT(*) > 1` must return 0 rows.
* **NULLs:** `NULL = NULL` is unknown; `NOT IN (subquery with NULL)` returns
  nothing — use `NOT EXISTS`. `COUNT(col)` skips NULLs, `COUNT(*)` does not.
  `AVG` ignores NULLs (decide if 0 is meant). Use `IS DISTINCT FROM` (or
  `EQUAL_NULL` in Snowflake, `<=>` in Spark) for null-safe comparison.
* **LEFT JOIN + WHERE on right table = INNER JOIN.** Put right-table filters in
  the `ON` clause.
* **Division:** guard zero (`NULLIF(den, 0)`), and cast to decimal/float where
  integer division truncates (Postgres, T-SQL, Redshift ints).
* **Dates:** half-open intervals `ts >= '2024-01-01' AND ts < '2024-02-01'`, never
  `BETWEEN` on timestamps. Convert to the reporting time zone *before*
  truncating to day/week/month. State the week start (ISO Monday vs Sunday).
* **Distinct counts don't add up** across days/segments — recompute at the
  target grain instead of summing daily uniques.
* **Window functions:** always specify `ORDER BY` and, for running sums, an
  explicit frame `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` (the default
  `RANGE` frame groups ties). `ROW_NUMBER` needs a deterministic tiebreaker.
* **Readability:** explicit column lists, explicit join types, table aliases
  that mean something (`o` for orders, not `t1`), `GROUP BY` column names (or
  `GROUP BY ALL` where supported), one clause per line, comments for business logic.
* **Safety:** analysis queries are read-only. Never run `DELETE`/`UPDATE`/`DROP`/
  `TRUNCATE`/`MERGE` unless the user explicitly asks, and show the statement first.

## Pitfalls checklist (review any query against this)

- [ ] Grain stated and achieved (check `COUNT(*)` vs `COUNT(DISTINCT key)`)
- [ ] No fan-out joins; dimension keys unique; SCD tables filtered to current or as-of
- [ ] Filters on partition / date columns present (cost + correctness)
- [ ] Time zone and fiscal calendar per `DATA_CONTEXT.md`
- [ ] Test/internal/deleted/fraud rows excluded per project conventions
- [ ] Late-arriving/incomplete current period flagged or excluded
- [ ] NULL handling explicit in `CASE`, joins, `NOT IN`, averages
- [ ] Integer division, currency mixing, unit mixing avoided

## Techstack variants

| Need | Where to look |
|------|---------------|
| Function names per warehouse (date math, string agg, JSON, arrays, safe cast, QUALIFY) | [references/dialects.md](references/dialects.md) |
| Ready-made patterns: cohorts, retention, funnels, sessions, dedupe, gaps & islands, YoY, SCD2 | [references/patterns.md](references/patterns.md) |
| Slow or expensive query | `sql-performance` skill |
| Running the query from Python / connecting | `warehouse-connections` skill |
| Turning it into a tested model | `dbt-analytics-engineering` skill |

Dialect quick picks: dedupe with `QUALIFY ROW_NUMBER() OVER (...) = 1` in
Snowflake, BigQuery, Databricks and DuckDB; use a subquery/CTE filter in
Postgres, Redshift (QUALIFY supported on newer Redshift — verify) and T-SQL.

## References

* [references/patterns.md](references/patterns.md) — open when the question
  matches a classic analytical shape (cohort, funnel, retention, sessions, YoY…).
* [references/dialects.md](references/dialects.md) — open when writing or
  translating dialect-specific functions.
* `scripts/sql_check.py` — static checks (SELECT *, cartesian joins, missing
  partition filter, NOT IN, BETWEEN on timestamps) + optional transpile via sqlglot.
