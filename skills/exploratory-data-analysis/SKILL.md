---
name: exploratory-data-analysis
description: >-
  Run a structured exploratory data analysis (EDA) on a file (CSV, TSV, Parquet,
  Excel, JSONL) or a warehouse table: shape, grain, primary keys, types,
  missingness, distributions, cardinality, outliers, relationships, time coverage
  and segment cuts, ending with a hypotheses log and next steps. Includes a
  profiling script and per-dialect SQL profiling queries. Use when the user says
  "explore", "profile", "EDA", "understand this dataset/table", "what's in this
  data", "first look", "summarize the columns", or before any analysis on data
  the agent has not seen yet.
---

# Exploratory data analysis

Turn an unknown dataset into a documented understanding: what one row means,
what can be trusted, and which questions are worth pursuing.

## Project context first

Read `DATA_CONTEXT.md` for the SQL dialect, Python stack (pandas / polars /
PySpark), known gotchas and sensitive-data rules. If missing, infer from the repo
and suggest `/da-setup`. If the data contains PII, follow the
`data-privacy-governance` skill: profile aggregates only, never print raw rows of
sensitive columns.

## Workflow

1. **Locate and size it.** File: size on disk and format. Table: row count and
   partition/clustering columns (always filter partitioned tables on large
   warehouses — see [references/sql-profiling.md](references/sql-profiling.md)).
2. **Automated profile.**
   - Files: `python3 <this-skill-dir>/scripts/profile_data.py <path> [--sheet NAME] [--sample 200000] [--out report.md]`
     (stdlib CSV/TSV/JSONL; pandas for Parquet/Excel; duckdb if installed).
   - Tables: run the dialect-specific profiling query from
     [references/sql-profiling.md](references/sql-profiling.md) — one pass,
     aggregate-only, sampled if the table is > ~100M rows.
3. **Establish the grain.** State "one row = one ___ per ___". Prove it: the
   candidate key must have `count(*) = count(distinct key)`. If no key is unique,
   find the duplicate pattern (exact dupes vs. versioned rows vs. fan-out from a join).
4. **Types and semantics.** For each column: physical type vs. meaning
   (ID, category, measure, timestamp, free text, flag). Flag numbers stored as
   text, dates as strings, mixed time zones, sentinel values (`-1`, `9999-12-31`,
   `'N/A'`, `0` for unknown).
5. **Missingness.** Null % per column, and *patterns*: missing together? only
   before a date (schema change)? only for one segment (instrumentation bug)?
6. **Distributions.** Measures: min / p1 / p50 / p99 / max, mean vs. median gap
   (skew), negatives where impossible, spikes at round numbers. Categories:
   cardinality, top-N with share, long tail, case/whitespace variants
   (`'US'`, `'us '`, `'USA'`).
7. **Outliers.** IQR (Q1 − 1.5·IQR, Q3 + 1.5·IQR) or robust z (|x − median| /
   (1.4826·MAD) > 3.5). Classify each as error, legitimate extreme, or
   different population. Never drop silently — record the rule.
8. **Time coverage.** Min/max date, rows per day/week (gaps, step changes,
   partial latest period), late-arriving data, timezone of timestamps.
9. **Relationships.** Correlations among numeric measures (Spearman when skewed),
   cross-tabs for categoricals, join coverage to related tables (% of foreign
   keys that match — orphans indicate pipeline issues).
10. **Segment cuts.** Repeat key distributions by the 2–3 most important
    dimensions (region, channel, product, cohort). Look for Simpson's-paradox
    style reversals.
11. **Write it up** (template below): findings, data issues, hypotheses log,
    recommended next analyses.

## Output template

```markdown
## EDA: <dataset> (<date>, <rows> rows × <cols> cols)
**Grain:** one row = … · **Key:** … (verified unique: yes/no)
**Coverage:** <min date> → <max date>, <gaps>
### Data issues (severity · column · issue · suggested handling)
### Key distributions & segments (3–6 bullets, with numbers)
### Hypotheses log
| # | Hypothesis | Evidence so far | Test to run | Status |
### Next steps
```

## Rules

* Aggregate before you look: never `SELECT *` without `LIMIT`; never print
  more than ~20 raw rows, and none from sensitive columns.
* Quote numbers with denominators ("12% of 48,210 rows"), not bare percentages.
* Separate **observation** ("refunds spike on Mondays") from **hypothesis**
  ("batch refund job runs Monday") — log the hypothesis with a test.
* Check the latest period is complete before comparing it to prior periods.
* Record every exclusion/cleaning rule you apply so the analysis is reproducible.

## Pitfalls

* Means on skewed data (revenue, session length) — report median and p90 too.
* `COUNT(column)` silently excludes nulls; `COUNT(*)` doesn't.
* Profiling a sample and reporting "distinct count" as if it were the population.
* Treating `0` and `NULL` as the same; empty strings vs. nulls in CSVs.
* Excel files: merged header rows, hidden sheets, totals rows at the bottom.

## Techstack variants

| Stack | How |
|-------|-----|
| pandas | `df.info()`, `df.describe(include="all")`, `df.isna().mean()`, `df[col].value_counts(dropna=False).head(20)` |
| polars | `df.describe()`, `df.null_count()`, `df[col].value_counts(sort=True)`; use `pl.scan_parquet` lazily for big files |
| PySpark / Databricks | `df.summary()`, `F.approx_count_distinct`, `percentile_approx`; Databricks `dbutils.data.summarize(df)` |
| DuckDB | `SUMMARIZE SELECT * FROM 'file.parquet';` — fastest local profiler for big files |
| Warehouse SQL | single-pass aggregate query per [references/sql-profiling.md](references/sql-profiling.md); use approximate distinct functions on large tables |
| Optional libs | `ydata-profiling`, `sweetviz`, `skimpy` for HTML reports if allowed |

## References

* [references/sql-profiling.md](references/sql-profiling.md) — copy-paste
  profiling queries for Snowflake, BigQuery, Databricks, Postgres/Redshift,
  SQL Server, DuckDB; open when profiling a warehouse table.
* `scripts/profile_data.py` — file profiler, markdown output, PII-name flags.
