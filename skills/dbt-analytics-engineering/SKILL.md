---
name: dbt-analytics-engineering
description: >-
  Build and maintain dbt projects the analytics-engineering way: staging /
  intermediate / marts layering, sources and freshness, ref(), generic,
  singular and unit tests, model contracts, incremental models and snapshots
  (SCD2), documentation, exposures, the dbt Semantic Layer / MetricFlow metrics,
  sqlfluff linting and slim CI with state:modified+. Works with dbt Core and dbt
  Cloud (Fusion engine) on Snowflake, BigQuery, Databricks, Redshift, Postgres,
  Fabric and DuckDB. Use when the user creates or edits dbt models, YAML, tests,
  macros or metrics, asks to "turn this query into a model", debugs a dbt run or
  compile error, or sets up dbt CI.
---

# dbt analytics engineering

Turn analysis SQL into tested, documented, reusable models that follow the
project's existing dbt conventions.

## Project context first

Read `DATA_CONTEXT.md` (`transformation`, `warehouse`, naming conventions), then
`dbt_project.yml`, `packages.yml` and 2–3 existing models in each layer. **Match
the house style** (folder names, prefixes, YAML layout, materializations)
over the defaults below. Check the dbt version (`dbt --version`) — features
like unit tests (1.8+) and model versions/contracts (1.5+) depend on it.

## Workflow

1. **Locate the layer** for the change:
   | Layer | Purpose | Materialization | Naming |
   |-------|---------|-----------------|--------|
   | `staging/<source>/` | 1:1 with a source table: rename, cast, light cleaning. No joins. | view | `stg_<source>__<entity>` |
   | `intermediate/` | Re-graining, joins, business logic building blocks | ephemeral / view | `int_<entity>_<verb>` |
   | `marts/<domain>/` | Business-facing facts & dimensions | table / incremental | `fct_<event>`, `dim_<entity>` |
2. **Declare sources** in `_<source>__sources.yml` with `loaded_at_field` +
   `freshness`; never hard-code `database.schema.table` in models — use
   `{{ source() }}` and `{{ ref() }}`.
3. **Write the model** as import CTEs → logical CTEs → final `SELECT` (see
   [references/dbt-patterns.md](references/dbt-patterns.md)).
4. **Test it**: primary key `unique` + `not_null` on every model; `relationships`
   for foreign keys; `accepted_values` for enums; unit tests for tricky logic.
5. **Document** grain and business meaning in the model's YAML `description`;
   column descriptions for anything non-obvious. Use `{{ doc() }}` blocks for
   shared definitions.
6. **Build only what changed**:
   `dbt build --select state:modified+ --defer --state path/to/prod-artifacts`
   (or `dbt build -s my_model+` locally). Inspect compiled SQL in `target/compiled/`.
7. **Lint**: `sqlfluff lint models/ --dialect <dialect>` (with the dbt templater if configured).

## Rules

* One model = one grain, stated in its description. Primary key tested.
* Staging is the **only** place that touches `source()`; marts never read staging of
  another domain without going through intermediate/marts.
* No `SELECT *` in marts; explicit columns make contracts and docs possible.
* Use `{{ dbt.date_trunc() }}`, `{{ dbt.datediff() }}`, `{{ dbt.safe_cast() }}`
  cross-database macros where portability matters.
* Incremental models must be **idempotent**: deterministic `unique_key`, a
  lookback window for late-arriving data, and `--full-refresh` must give the same answer.
* Avoid `{{ this }}` lookups without `{% if is_incremental() %}` guards.
* Contracts (`contract: {enforced: true}`) on public/mart models consumed by BI.
* Never run `dbt run`/`build` against production targets from an agent session
  unless explicitly asked; default to the dev target.
* Keep Jinja light — if a macro is harder to read than the SQL it generates, inline the SQL.

## Tests cheat sheet

```yaml
models:
  - name: fct_orders
    description: One row per order (grain = order_id). Net revenue in USD excl. tax.
    config:
      contract: {enforced: true}
    columns:
      - name: order_id
        data_type: varchar
        data_tests: [unique, not_null]          # `tests:` in dbt < 1.8
      - name: customer_id
        data_type: varchar
        data_tests:
          - relationships: {to: ref('dim_customers'), field: customer_id}
      - name: status
        data_type: varchar
        data_tests:
          - accepted_values: {values: ['placed', 'shipped', 'returned', 'cancelled']}
```

Unit test (dbt ≥ 1.8) — tests logic on mocked inputs, no warehouse data needed:

```yaml
unit_tests:
  - name: net_revenue_excludes_refunds
    model: fct_orders
    given:
      - input: ref('stg_shop__orders')
        rows:
          - {order_id: 1, gross_amount: 100, refund_amount: 20}
    expect:
      rows:
        - {order_id: 1, net_revenue: 80}
```

Packages worth knowing: `dbt_utils` (surrogate keys, date spine, equality
tests), `dbt_expectations` (distribution/range tests), `dbt_project_evaluator`
(lints DAG structure), `audit_helper` (compare old vs new model output).

## Techstack variants

| Warehouse | Incremental strategy to prefer | Notes |
|-----------|-------------------------------|-------|
| Snowflake | `merge` (or `delete+insert`, `microbatch`) | `cluster_by` config; transient tables by default |
| BigQuery | `insert_overwrite` with `partition_by` | `require_partition_filter`, `cluster_by` |
| Databricks | `merge` / `replace_where` / `microbatch` | `liquid_clustered_by`, Delta by default |
| Redshift | `delete+insert` / `merge` | `dist`/`sort` configs |
| Postgres | `delete+insert` / `merge` (PG15+) | indexes config |
| Fabric / SQL Server | `delete+insert` | adapter `dbt-fabric` |
| DuckDB | `delete+insert` / `append` | great for local CI with sample data |

## References

* [references/dbt-patterns.md](references/dbt-patterns.md) — model templates
  (staging, incremental, snapshot), semantic layer metric YAML, CI setup,
  sqlfluff config, debugging common errors.
* `sql-analysis` skill — SQL correctness rules apply inside every model.
* `data-quality` skill — beyond dbt tests (reconciliation, anomaly checks).
