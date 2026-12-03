---
name: metrics-and-kpis
description: >-
  Define, document and compute business metrics and KPIs rigorously: metric specs
  (definition, formula, grain, filters, time zone, owner, source, caveats), metric
  and driver trees, north-star vs input vs guardrail metrics, ratio vs absolute
  metrics, cohort vs calendar metrics, and semantic layers (dbt MetricFlow / dbt
  Semantic Layer, Cube, LookML, Power BI measures) so each metric has exactly one
  definition. Includes SQL for DAU/MAU, retention, churn, MRR/ARR, LTV, CAC payback,
  funnels, AOV, GMV, NPS, inventory turns, OTIF. Use when the user asks to define,
  standardise, choose or calculate a KPI, build a KPI dashboard spec, reconcile two
  numbers that "should match", design a metric tree, or set OKR / success metrics.
---

# Metrics and KPIs

Turn vague business questions ("how are we doing on retention?") into precise,
reproducible, single-source metric definitions that can be computed in SQL,
Python or a BI tool and will give the same number everywhere.

## Project context first

Read `DATA_CONTEXT.md`: `industry`, the **Key metrics** table, `sql_dialect`,
`transformation` (dbt?) and `bi_tool`. If a metric is already defined there or in
a semantic layer (`models/**/semantic_models*.yml`, `*.lkml`, Power BI measures,
Cube `schema/`), **reuse that definition** — do not invent a parallel one. If
the context file is missing, suggest `/da-setup`; for industry-standard starters
see `skills/data-project-context/references/industry-profiles.md`.

## Workflow

1. **Clarify the decision.** Ask what decision the metric informs and who acts
   on it. A metric nobody acts on is a vanity metric.
2. **Classify the metric** (record it in the spec):
   * *North-star* — one company/product-level outcome that captures delivered value.
   * *Input / driver* — levers teams move that cause the north star (activation rate, AOV).
   * *Guardrail* — must not degrade while optimising (latency, refund rate, unsubscribe rate).
   * *Diagnostic* — used only to explain movement; not a target.
3. **Write the spec** using [assets/metric-spec.template.yml](assets/metric-spec.template.yml).
   Every spec must pin down:
   * **Entity & grain** — what is counted (user, account, order) and at what time grain.
   * **Formula** — numerator and denominator separately for ratios.
   * **Filters / exclusions** — test accounts, internal users, fraud, cancelled orders, bots.
   * **Time** — event time vs processing time, time zone, calendar vs fiscal, window
     (day, trailing 7/28, calendar month), and *when the period is considered complete*.
   * **Attribution date** — e.g. refunds attributed to order date or refund date.
   * **Source of truth** — table/model + owner.
   * **Caveats** — lags, known data gaps, definition changes with dates.
4. **Build or reuse a driver tree** (below) so the metric connects to levers.
5. **Implement once**, in the most upstream shared layer available:
   semantic layer > dbt model > governed view > BI measure > ad-hoc SQL/notebook.
   SQL patterns: [references/metric-library.md](references/metric-library.md).
6. **Validate**: reconcile to an existing report or finance number for a past
   period; check edge cases (zero denominators, partial periods, nulls, duplicates).
7. **Document & publish**: add the spec to the metric catalogue / dbt YAML /
   `DATA_CONTEXT.md` key-metrics table; note the version and date.

## Driver trees

Decompose an outcome multiplicatively or additively until leaves are actionable:

```
Revenue = Active customers × Orders per customer × AOV
        Active customers = Retained + New + Reactivated
        AOV = Units per order × Avg unit price × (1 − discount rate)
```

```
ARR(t) = ARR(t−1) + New + Expansion − Contraction − Churn + Reactivation
```

Rules for trees: each node has one definition; children must reconcile to the
parent (sum or product — check numerically); prefer leaves owned by one team.
Use the tree for target setting (sensitivity: +1pp conversion = +$X) and for
root-cause work (see `metric-investigation`).

## Ratio vs absolute metrics

* Always store and expose **numerator and denominator** separately; compute the
  ratio at the final aggregation. **Never average ratios** across segments or
  days — use Σnum ÷ Σden (an average of daily conversion rates ≠ period conversion rate).
* Ratio movements can come from the denominator (mix) — pair every ratio with
  its absolute volume on dashboards.
* Distinguish *rate per entity* (orders per customer) from *share of entities*
  (% customers who ordered).
* For heavy-tailed values (revenue per user) show median / p90 alongside mean.

## Cohort vs calendar metrics

| | Calendar (period) metric | Cohort metric |
|--|--|--|
| Groups by | when the event happened | when the entity started (signup, first order, install) |
| Example | monthly churn rate | month-3 retention of the Jan signup cohort |
| Good for | operations, finance reporting | product changes, lifecycle effects |
| Watch out | mixes old and new customers (mix shift) | recent cohorts are **right-censored** — compare at equal age only |

Retention: state *classic* (active exactly on day N / in month N) vs *rolling*
(active on or after day N) vs *bracket* (active in days N–M).

## Semantic layers — one definition, many tools

| Layer | Where definitions live | Notes |
|-------|-----------------------|-------|
| dbt Semantic Layer / MetricFlow | `semantic_models:` + `metrics:` in YAML | types: simple, ratio, derived, cumulative, conversion; queried via `dbt sl query` / `mf query` |
| Cube | `model/cubes/*.yml` measures/dimensions | REST/GraphQL/SQL API, pre-aggregations |
| LookML (Looker) | `measure:` in `.view.lkml`, explores define joins | use `sql_distinct_key` / symmetric aggregates to avoid fan-out |
| Power BI | DAX measures in the semantic model (TMDL/PBIP) | define in a shared semantic model, not per report |
| Snowflake / Databricks | Semantic views / metric views (if enabled) | check account features first |

Example (dbt MetricFlow, ratio metric):

```yaml
metrics:
  - name: conversion_rate
    label: Session conversion rate
    description: Orders ÷ sessions, excluding internal traffic. Grain: day (UTC).
    type: ratio
    type_params:
      numerator: orders
      denominator: sessions
    filter: "{{ Dimension('session__is_internal') }} = false"
```

When the project has a semantic layer, **query it instead of writing raw SQL**
for governed metrics, and propose new metrics as YAML changes, not ad-hoc queries.

## Rules

* One metric, one name, one definition. If two definitions are needed, give
  them two names (`active_users_7d`, `active_users_28d`).
* Name units and currency in the label (`net_revenue_usd`, `% of sessions`).
* Exclude incomplete periods from trends, or mark them visibly.
* Version definitions: when a definition changes, record the date and backfill
  or annotate the break.
* Pair every target metric with at least one guardrail.
* Make sure the metric is **sensitive** (moves when behaviour changes) and
  **not trivially gameable**.

## Pitfalls

* Fan-out joins (one order × many line items) inflate sums — aggregate to the
  metric grain before joining.
* `COUNT(DISTINCT user_id)` over a month ≠ Σ daily distinct users.
* Time-zone mismatch between event timestamps (UTC) and business day (local).
* Late-arriving data (refunds, claims, chargebacks) — define maturity windows.
* Survivorship: computing LTV only from customers still active.
* Simpson's paradox: aggregate ratio moves opposite to every segment due to mix.
* Denominator drift: "active user" definition changed in the product.

## Techstack variants

* **SQL** — patterns in [references/metric-library.md](references/metric-library.md); adapt date
  functions to `sql_dialect` (`DATE_TRUNC('month', ts)` in Snowflake/Postgres/Databricks/DuckDB,
  `DATE_TRUNC(ts, MONTH)` in BigQuery, `DATETRUNC(month, ts)` in T-SQL 2022+).
* **dbt** — put metric logic in a mart model + semantic model YAML; add tests
  (`not_null`, `unique` on grain keys, `accepted_range` on ratios).
* **Python** — compute numerator/denominator with `groupby(...).agg(num=..., den=...)`
  then divide; never `.mean()` a ratio column.
* **Power BI** — `DIVIDE([Numerator], [Denominator])` measures; time intelligence
  needs a marked date table (see `powerbi` skill).
* **Excel** — keep inputs in a table and compute ratios with `SUM(num)/SUM(den)`,
  never `AVERAGE` of a ratio column.

## References

* [references/metric-library.md](references/metric-library.md) — open when you need SQL for a
  standard metric (engagement, retention, churn, MRR, LTV, CAC, funnels, commerce, ops).
* [assets/metric-spec.template.yml](assets/metric-spec.template.yml) — copy for every new metric.
* `skills/data-project-context/references/industry-profiles.md` — industry starter KPIs.
