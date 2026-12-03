---
name: bi-dashboards
description: >-
  Design and build effective BI dashboards and data apps: audience and decision
  mapping, KPI hierarchy, layout (F/Z pattern, overview → trend → breakdown →
  detail), filters and drill paths, performance, refresh and data freshness,
  governance and adoption. Includes tool guides for Tableau (calculated fields,
  LOD expressions, table calcs, extracts), Looker (LookML views, explores,
  measures), Looker Studio, Metabase, Apache Superset and Streamlit (cached,
  secrets-safe Python apps). Use when the user asks to design, build, review or
  speed up a dashboard, report page, KPI scorecard, self-serve explore or data
  app, or when bi_tool is tableau, looker, looker-studio, metabase, superset,
  streamlit or dash. For Power BI use the powerbi skill; for Excel, excel-reporting.
---

# BI dashboards

A dashboard is a decision tool, not a data dump. Every element must answer a
question a named audience asks on a known cadence.

## Project context first

Read `DATA_CONTEXT.md`: `bi_tool` picks the reference below, `key_metrics`
gives definitions (reuse the semantic layer — dbt metrics, LookML, Tableau
published data sources — never redefine metrics in a dashboard), `Sensitive
data` drives row-level security, `warehouse` affects live vs extract choices.
Power BI → `powerbi` skill; Excel → `excel-reporting`.

## Workflow

1. **Brief** (write it down, 6 lines): audience · decisions it supports · top 3–5
   questions · cadence (daily ops / weekly review / monthly exec) · grain and
   history needed · access/security.
2. **KPI hierarchy**: 1 north-star or primary KPI → 3–6 driver KPIs → diagnostic
   breakdowns. Each KPI: definition (from DATA_CONTEXT/semantic layer), target or
   comparison (vs target, vs prior period, vs same period last year), owner.
3. **Data model**: one curated, documented source per dashboard (mart / view /
   published data source) at the right grain; pre-aggregate heavy tables; no
   complex joins inside the BI tool when the warehouse can do them.
4. **Wireframe** before building (boxes on paper or markdown):
   ```
   ┌ Title + period + freshness ──────────────── filters ┐
   │ KPI  KPI  KPI  KPI   (value, Δ vs comparison, spark) │
   │ Main trend of primary KPI (with target/event marks)  │
   │ Breakdown A (sorted bar)  │ Breakdown B (sorted bar) │
   │ Detail table (top N, exceptions, drill-through)      │
   └──────────────────────────────────────────────────────┘
   ```
5. **Build** in the tool (references below) using `data-visualization` design rules.
6. **Validate**: every KPI reconciles to a SQL query for at least one period and
   one filter combination; test filters, edge cases (empty selections, partial
   periods), RLS with test users.
7. **Performance pass**: initial load < 5 s target; see Performance.
8. **Ship**: description/"About" panel (definitions, sources, freshness, owner),
   alerting/subscriptions, usage monitoring; retire or merge unused dashboards.

## Layout and interaction rules

* **Top-left = most important** (F/Z reading pattern). KPIs on top, detail at bottom.
* **≤ 1 screen** for the overview; one theme per page; ≤ 6–8 visuals per page.
* **Every KPI has context**: comparison delta (abs and %), direction color
  consistent with "good" (not always green = up — e.g. churn up is bad), sparkline.
* **Consistent filters**: global filters in one place, show active filters in the
  title/subtitle; defaults that load fast (e.g. last 13 weeks).
* **Drill paths**: overview → breakdown → record-level detail (drill-through or
  linked dashboard), not everything on one page.
* **Freshness** visible: "Data through 2025-06-30 06:00 UTC".
* **Same metric, same color, same name** across all pages.
* **Mobile/embedded** layouts if executives read on phones.
* Text boxes for definitions and "how to read" — short, near the visual.

## Performance

* Push computation to the warehouse: aggregated tables/materialized views at
  dashboard grain; partition/cluster on the date filter column.
* Extracts / imports / caching for heavy dashboards; live connections only where
  freshness matters (and the warehouse can handle concurrency — watch costs).
* Limit high-cardinality filters and quick filters showing "only relevant values".
* Avoid row-level calcs over huge tables in the BI tool (string parsing, nested
  IFs); precompute in SQL/dbt.
* Fewer, smaller visuals; detail tables with top-N and pagination.
* Measure: Tableau *Performance Recording*, Looker *SQL tab / query performance*,
  Superset/Metabase query logs, warehouse query history.

## Governance

* Certified/published data sources and metrics; dashboard owner and review date.
* Row-level security in the tool *or* the warehouse (prefer warehouse policies
  when multiple tools read the same data).
* Version control where supported: LookML (git-native), Tableau via `.twb` XML /
  Tableau Server REST, Superset/Metabase via export (YAML/JSON) + API, Streamlit
  as code.

## Tool references

| `bi_tool` | Reference |
|-----------|-----------|
| tableau | [references/tableau.md](references/tableau.md) — calc fields, LODs, table calcs, extracts, performance |
| looker | [references/looker.md](references/looker.md) — LookML views, explores, measures, PDTs, testing |
| looker-studio | [references/looker-studio.md](references/looker-studio.md) — data sources, blending, calculated fields, BigQuery tips |
| metabase, superset | [references/metabase-superset.md](references/metabase-superset.md) — questions/models, virtual datasets, Jinja, caching |
| streamlit, dash | [references/streamlit.md](references/streamlit.md) — runnable app pattern with caching and secrets |

## Pitfalls

* Building before agreeing definitions — the #1 reason dashboards are distrusted.
* Averages of ratios across filters; distinct counts that are summed across days.
* Mixed time zones between source and dashboard; partial current period shown as
  a drop (grey it out or exclude).
* Too many filters → combinations nobody validated.
* Dashboards that duplicate an existing one with slightly different numbers —
  search the catalog first.

## References

See the table above; for chart choice and styling use the `data-visualization`
skill, for narrative summaries alongside dashboards use `analysis-reporting`.
