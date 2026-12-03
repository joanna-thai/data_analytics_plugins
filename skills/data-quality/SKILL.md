---
name: data-quality
description: >-
  Design and run data quality (DQ) checks and reconciliations: completeness,
  uniqueness, validity, consistency, timeliness/freshness and accuracy, written as
  SQL, pandas, dbt tests, Great Expectations, pandera or Soda checks, plus
  cross-system reconciliation (row counts, sums, hash diffs) and anomaly
  thresholds for alerting. Includes a declarative check runner for CSV/Parquet.
  Use when the user asks to "validate", "test the data", "check data quality",
  "reconcile", "why don't the numbers match", "add dbt tests", "data contract",
  "monitor freshness", find duplicates/nulls/orphans, or before publishing any
  number to stakeholders.
---

# Data quality

Make data trustworthy *before* it is analysed or published: define explicit
expectations, test them automatically, and reconcile against a source of truth.

## Project context first

Read `DATA_CONTEXT.md` for the warehouse/dialect, transformation tool (dbt?),
existing DQ tooling, known gotchas and metric definitions. Reuse the tooling the
project already has — don't introduce Great Expectations into a dbt project that
only needs `dbt test`. If missing, infer from the repo and suggest `/da-setup`.

## Workflow

1. **Scope**: which table/file, which downstream use (dashboard, model, finance
   report)? Criticality decides severity (`error` blocks, `warn` notifies).
2. **Profile first** (use the `exploratory-data-analysis` skill) so thresholds
   are based on observed data, not guesses.
3. **Write expectations by dimension** (table below). Start with the
   "minimum viable suite": primary key unique + not null, foreign keys
   resolve, required columns not null, accepted values for enums, freshness,
   row-count within expected band.
4. **Implement in the project's tool** (see Techstack variants). For quick
   file-level checks: `python3 <this-skill-dir>/scripts/dq_check.py data.csv --config checks.json`
   (example: [assets/checks.example.json](assets/checks.example.json); exit code
   1 if any `error` check fails — CI friendly).
5. **Reconcile** against the source system when numbers will be compared to
   another report — see [references/reconciliation.md](references/reconciliation.md).
6. **Report**: pass/fail table, failing-row samples (non-sensitive columns only),
   likely root cause, owner, fix. Never "fix" data silently in an analysis;
   document the rule and raise it upstream.

## Dimensions and canonical checks

| Dimension | Question | Checks |
|-----------|----------|--------|
| Completeness | Is everything there? | not-null on required cols; row count vs. expected/previous; all partitions/dates present; join coverage |
| Uniqueness | Any duplicates? | PK unique; composite key unique; no exact duplicate rows |
| Validity | Values in allowed domain? | accepted values; ranges (amount ≥ 0); regex (email, ISO country); types parse; dates not in future |
| Consistency | Agree internally and across tables? | FK → PK exists; `end_at ≥ start_at`; line items sum to order total; same metric equal across marts |
| Timeliness | Fresh enough? | `max(loaded_at)` within SLA; no lag growth |
| Accuracy | Matches reality / source? | reconciliation to source system or finance ledger; spot-check samples |

SQL and pandas snippets for each: [references/check-catalogue.md](references/check-catalogue.md).

## Anomaly thresholds (for volume/metric monitors)

* Compare to the **same weekday** last 4–8 weeks, not yesterday (weekly seasonality).
* Flag when |x − median| / (1.4826 · MAD) > 3.5 (robust z), or outside
  [p1, p99] of the trailing window. Use % change bands only for stable series.
* Require **two** consecutive breaches before paging for noisy series; always
  alert immediately on zero rows or freshness breach.
* Store check results (table `dq_results`: run_at, check, table, status,
  observed, threshold) so trends and flakiness are visible.

## Rules

* Every check has: name, severity, owner, and what to do when it fails.
* Test at the boundaries: on ingestion (sources), after transformations
  (marts), and before publishing (metrics).
* Prefer row-level failing-record queries over boolean results — they speed up triage.
* Thresholds come from data (profiling), are documented, and are reviewed.
* Treat a check that is always failing as a broken check: fix or delete it.

## Pitfalls

* `NOT IN (subquery)` returns nothing if the subquery has a NULL — use `NOT EXISTS` or a LEFT JOIN anti-join.
* Uniqueness tests on a column that should be unique *per snapshot*, not globally (SCD2 tables).
* Freshness on `updated_at` when the loader writes `loaded_at` — test the column the SLA is about.
* Timezone mismatches making "yesterday" incomplete.
* Reconciling numbers that use different definitions (gross vs. net, booking vs. recognition date).

## Techstack variants

| Stack | Use |
|-------|-----|
| dbt | generic tests `unique`, `not_null`, `accepted_values`, `relationships`; `dbt-utils` / `dbt-expectations` packages; `source freshness`; model contracts (`contract: enforced: true`); `severity`/`warn_if`/`error_if` configs |
| Python pipelines | `pandera` DataFrameSchema (pandas & polars) for typed contracts; Great Expectations (GX Core) suites + checkpoints for docs/data-docs |
| SQL-only / warehouse | Soda Core (SodaCL YAML); Snowflake Data Metric Functions; Databricks Lakehouse Monitoring / DLT expectations (`@dlt.expect_or_drop`); BigQuery Dataplex data quality scans |
| Files / ad hoc | `scripts/dq_check.py` with a JSON (or YAML if PyYAML) config |

Examples for each: [references/tooling.md](references/tooling.md).

## References

* [references/check-catalogue.md](references/check-catalogue.md) — SQL + pandas
  for every check type; open when writing checks by hand.
* [references/reconciliation.md](references/reconciliation.md) — counts, sums,
  hash diffs and tolerance rules between two systems; open for "numbers don't match".
* [references/tooling.md](references/tooling.md) — dbt, GX, pandera, Soda,
  Databricks/Snowflake native examples.
* `scripts/dq_check.py` + `assets/checks.example.json` — declarative file checks.
