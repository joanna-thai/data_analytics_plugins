# Looker (LookML) reference

LookML is git-native: views (tables + fields), explores (join graphs users query),
models (connection + explores). Define each metric once here.

## View

```lookml
view: orders {
  sql_table_name: analytics.fct_orders ;;

  dimension: order_id {
    primary_key: yes                 # required for correct symmetric aggregates
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension_group: ordered {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    datatype: timestamp
    convert_tz: no                   # set deliberately; match DATA_CONTEXT time zone
    sql: ${TABLE}.ordered_at ;;
  }

  dimension: status { type: string sql: ${TABLE}.status ;; }

  dimension: net_amount {
    hidden: yes
    type: number
    sql: ${TABLE}.net_amount ;;
    value_format_name: usd
  }

  measure: count { type: count drill_fields: [order_id, ordered_date, status] }

  measure: net_revenue {
    type: sum
    sql: ${net_amount} ;;
    filters: [status: "-cancelled"]
    value_format_name: usd_0
    description: "Net revenue after refunds and discounts, excl. tax."
  }

  measure: customers { type: count_distinct sql: ${TABLE}.customer_id ;; }

  measure: aov {
    type: number
    sql: ${net_revenue} / NULLIF(${count}, 0) ;;
    value_format_name: usd
  }
}
```

## Explore + joins

```lookml
explore: orders {
  label: "Orders"
  join: customers {
    type: left_outer
    relationship: many_to_one         # correct relationship → correct fan-out handling
    sql_on: ${orders.customer_id} = ${customers.customer_id} ;;
  }
  join: order_items {
    type: left_outer
    relationship: one_to_many
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
  }
  always_filter: { filters: [orders.ordered_date: "last 90 days"] }   # protects cost
  access_filter: { field: customers.region user_attribute: allowed_region }  # RLS
}
```

Symmetric aggregates prevent double counting across one-to-many joins **only if
primary keys are defined** in every view.

## Period-over-period

```lookml
dimension_group: ordered { type: time timeframes: [date, month, year] sql: ... ;; }
# Native PoP measure (newer Looker versions) — verify availability:
measure: net_revenue_py {
  type: period_over_period
  based_on: net_revenue
  based_on_time: ordered_year
  period: year
  kind: previous
}
```
Alternative: filtered measures with templated filters / liquid, or a date
dimension table with offset columns.

## Derived tables

```lookml
view: customer_facts {
  derived_table: {
    sql: SELECT customer_id, MIN(ordered_at) AS first_order_at, COUNT(*) AS lifetime_orders
         FROM analytics.fct_orders GROUP BY 1 ;;
    datagroup_trigger: daily_etl      # persistent derived table (PDT), rebuilt on ETL
  }
  dimension: customer_id { primary_key: yes hidden: yes }
  dimension_group: first_order { type: time sql: ${TABLE}.first_order_at ;; }
  dimension: lifetime_orders { type: number }
}

datagroup: daily_etl {
  sql_trigger: SELECT MAX(loaded_at) FROM analytics.etl_log ;;
  max_cache_age: "24 hours"
}
```
Prefer building such tables in dbt and referencing them with `sql_table_name`.

## Workflow and quality

* Develop in *Development Mode* on a branch; validate LookML; run **Content
  Validator** before deploying to production.
* LookML **data tests**:
  ```lookml
  test: revenue_matches_finance_2024 {
    explore_source: orders {
      column: net_revenue {}
      filters: [orders.ordered_year: "2024"]
    }
    assert: revenue_is_expected { expression: round(${orders.net_revenue}, 0) = 12345678 ;; }
  }
  ```
* Use `sql_always_where` / `always_filter` on huge tables, aggregate awareness
  (`aggregate_table`) for speed.
* Spectacles / Looker API for CI checks; LookML dashboards (`.dashboard.lookml`)
  for version-controlled dashboards.
