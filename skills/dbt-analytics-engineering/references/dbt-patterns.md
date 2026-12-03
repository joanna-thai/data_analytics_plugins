# dbt patterns

## Project layout

```
models/
├── staging/
│   └── shop/
│       ├── _shop__sources.yml
│       ├── _shop__models.yml
│       ├── stg_shop__orders.sql
│       └── stg_shop__customers.sql
├── intermediate/
│   └── finance/int_orders_joined_to_payments.sql
└── marts/
    ├── finance/{fct_orders.sql, _finance__models.yml}
    └── marketing/dim_customers.sql
snapshots/  macros/  seeds/  tests/ (singular)  analyses/
```

`dbt_project.yml`:
```yaml
models:
  my_project:
    staging:      {+materialized: view, +schema: staging}
    intermediate: {+materialized: ephemeral}
    marts:        {+materialized: table}
```

## Sources with freshness

```yaml
version: 2
sources:
  - name: shop
    database: raw
    schema: shop
    loaded_at_field: _loaded_at
    freshness:
      warn_after: {count: 12, period: hour}
      error_after: {count: 24, period: hour}
    tables:
      - name: orders
        columns:
          - name: id
            data_tests: [not_null]
```
Run `dbt source freshness`. (In newer dbt versions `freshness`/`loaded_at_field`
may live under `config:` — follow the version's docs.)

## Staging model

```sql
-- stg_shop__orders.sql  · grain: one row per order (latest version)
with source as (
    select * from {{ source('shop', 'orders') }}
),

renamed as (
    select
        cast(id as varchar)                         as order_id,
        cast(customer_id as varchar)                as customer_id,
        lower(trim(status))                         as status,
        cast(amount_cents as numeric(18, 2)) / 100  as gross_amount,
        cast(created_at as timestamp)               as ordered_at,
        cast(updated_at as timestamp)               as updated_at,
        _loaded_at
    from source
    where not coalesce(is_test, false)
),

deduped as (
    {{ dbt_utils.deduplicate(relation='renamed', partition_by='order_id',
                             order_by='updated_at desc, _loaded_at desc') }}
)

select * from deduped
```

## Mart model

```sql
-- fct_orders.sql · grain: one row per order_id
with orders as (select * from {{ ref('stg_shop__orders') }}),
     refunds as (
        select order_id, sum(amount) as refund_amount
        from {{ ref('stg_shop__refunds') }}
        group by order_id                                   -- aggregate BEFORE joining
     )

select
    o.order_id,
    o.customer_id,
    o.status,
    o.ordered_at,
    {{ dbt.date_trunc('day', 'o.ordered_at') }}           as order_date,
    o.gross_amount,
    coalesce(r.refund_amount, 0)                            as refund_amount,
    o.gross_amount - coalesce(r.refund_amount, 0)           as net_revenue
from orders o
left join refunds r using (order_id)
```

## Incremental model (idempotent, with lookback)

```sql
{{ config(
    materialized='incremental',
    unique_key='event_id',
    incremental_strategy='merge',
    on_schema_change='append_new_columns'
) }}

select event_id, user_id, event_name, event_ts, cast(event_ts as date) as event_date
from {{ ref('stg_app__events') }}
{% if is_incremental() %}
where event_ts >= (select {{ dbt.dateadd('day', -3, 'max(event_ts)') }} from {{ this }})   -- 3-day lookback
{% endif %}
```

`microbatch` strategy (dbt ≥ 1.9) processes by time batches with built-in
backfill: `materialized='incremental', incremental_strategy='microbatch',
event_time='event_ts', batch_size='day', begin='2023-01-01', lookback=3`.

## Snapshot (SCD Type 2)

dbt ≥ 1.9 YAML style:
```yaml
snapshots:
  - name: customers_snapshot
    relation: source('shop', 'customers')
    config:
      unique_key: id
      strategy: timestamp
      updated_at: updated_at
      dbt_valid_to_current: "to_date('9999-12-31')"   # optional; dialect-specific
```
Older versions use `{% snapshot %}` blocks in `snapshots/*.sql`. Query current
rows with `dbt_valid_to is null` (or the sentinel date) and do as-of joins on
`dbt_valid_from`/`dbt_valid_to`.

## Singular test

```sql
-- tests/assert_net_revenue_not_negative.sql  (returns failing rows)
select order_id, net_revenue from {{ ref('fct_orders') }} where net_revenue < 0
```

## Semantic Layer / MetricFlow

```yaml
semantic_models:
  - name: orders
    model: ref('fct_orders')
    defaults: {agg_time_dimension: order_date}
    entities:
      - {name: order, type: primary, expr: order_id}
      - {name: customer, type: foreign, expr: customer_id}
    dimensions:
      - {name: order_date, type: time, type_params: {time_granularity: day}}
      - {name: status, type: categorical}
    measures:
      - {name: net_revenue, agg: sum}
      - {name: order_count, agg: count, expr: order_id}

metrics:
  - name: net_revenue
    label: Net revenue
    type: simple
    type_params: {measure: net_revenue}
  - name: average_order_value
    label: AOV
    type: ratio
    type_params: {numerator: net_revenue, denominator: order_count}
```
Query: `dbt sl query --metrics net_revenue --group-by metric_time__month` (dbt
Cloud) or `mf query ...` (MetricFlow CLI, dbt Core). The YAML spec has been
evolving — check the installed version.

## Exposures (link models to dashboards)

```yaml
exposures:
  - name: exec_revenue_dashboard
    type: dashboard
    maturity: high
    url: https://app.powerbi.com/...
    owner: {name: Analytics, email: analytics@example.com}
    depends_on: [ref('fct_orders'), ref('dim_customers')]
```

## Slim CI

```bash
# in CI, with production manifest downloaded to ./prod-artifacts
dbt deps
dbt build --select state:modified+ --defer --state ./prod-artifacts --target ci
```
dbt Cloud: enable "defer to production" CI jobs. Add `dbt_project_evaluator`
and `sqlfluff lint` as CI steps.

## sqlfluff config (`.sqlfluff`)

```ini
[sqlfluff]
templater = dbt
dialect = snowflake
max_line_length = 120

[sqlfluff:rules:capitalisation.keywords]
capitalisation_policy = lower

[sqlfluff:templater:dbt]
project_dir = .
```
The `jinja` templater is faster and needs no warehouse connection; the `dbt`
templater is more accurate.

## Debugging common errors

| Symptom | Likely cause / fix |
|---------|-------------------|
| `Compilation Error ... depends on a node named X which was not found` | Typo in `ref()`, model disabled, or package not installed (`dbt deps`) |
| `unique` test fails on a mart | Fan-out join upstream — aggregate before joining; find dupes with `select key, count(*) ... having count(*) > 1` |
| Incremental model drifts from full refresh | Non-deterministic `unique_key`, missing lookback, or late data; compare with `audit_helper.compare_relations` |
| Model works in dev, fails in prod | Different schema/database via `generate_schema_name`, missing grants (`grants:` config), different target vars |
| Slow `dbt build` | Materialize heavy ephemeral chains as tables, use incremental, run with `--threads`, check warehouse size |
| `Database Error` | Read `target/run/.../model.sql` and run it directly in the warehouse to get the native error |
