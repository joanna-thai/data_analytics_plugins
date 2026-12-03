# Metabase and Apache Superset

Both are open-source, SQL-centric BI tools. Keep logic in the warehouse (dbt
marts/views); use the tool's semantic features for reusable definitions.

## Metabase

* **Questions**: query builder (GUI) or **native SQL**. **Models**: curated,
  documented datasets (saved questions promoted to models) with column metadata —
  build dashboards on models, not raw tables.
* **Metrics** / segments (in the Table Metadata / Data Model admin) define reusable
  aggregations and filters.
* SQL variables:
  ```sql
  SELECT date_trunc('week', ordered_at) AS week, sum(net_amount) AS revenue
  FROM marts.fct_orders
  WHERE {{date_range}}          -- Field Filter mapped to fct_orders.ordered_at
  [[AND region = {{region}}]]   -- optional clause (removed when the filter is empty)
  GROUP BY 1 ORDER BY 1
  ```
  Field Filters (type *Field filter*) produce smart widgets and push the
  predicate into SQL.
* Dashboards: link filters to every card; *click behavior* for drill-through to
  another dashboard/question; subscriptions (email/Slack) and alerts.
* Caching: per-question/dashboard cache policies (Enterprise/Pro for granular);
  sync/scan schedules for metadata.
* Permissions: data permissions per group (no SQL vs SQL access), sandboxing
  (row-level) in paid editions.
* Version control: Serialization (`metabase export`/`import`, Pro/Enterprise)
  produces YAML; otherwise use the REST API (`/api/card`, `/api/dashboard`).

## Apache Superset

* **Datasets**: physical (a table) or **virtual** (a SQL query). Define
  **metrics** (`SUM(net_amount)`, `COUNT(DISTINCT customer_id)`) and calculated
  columns on the dataset — reused across charts.
* **SQL Lab** for exploration; save queries as virtual datasets.
* Jinja templating in SQL (enable `ENABLE_TEMPLATE_PROCESSING`):
  ```sql
  SELECT region, SUM(net_amount) AS revenue
  FROM marts.fct_orders
  WHERE ordered_at >= '{{ from_dttm }}' AND ordered_at < '{{ to_dttm }}'
  {% if filter_values('region') %}
    AND region IN {{ filter_values('region') | where_in }}
  {% endif %}
  GROUP BY 1
  ```
* Dashboards: native filters (with cascading/dependent filters), cross-filtering,
  drill to detail; time grain and time range controls.
* Performance: results cache (Redis) with `CACHE_DEFAULT_TIMEOUT`, async queries
  (Celery), per-dataset cache timeout; pre-aggregate in the warehouse.
* Security: roles + dataset/schema permissions; **row-level security** filters by
  role (Security → Row Level Security).
* Version control: export dashboards/datasets/databases as YAML zip
  (`superset export-dashboards` / UI export) and import via CLI/API in CI;
  `preset-cli` for Preset.

## Choosing

| Need | Metabase | Superset |
|------|----------|----------|
| Business users self-serve with GUI | ✅ strongest | ⚠️ |
| SQL-heavy analysts, many chart types | ✅ | ✅ strongest |
| Embedding | ✅ (static/interactive embedding) | ✅ (embedded SDK) |
| Simple self-hosting | ✅ single JAR/container | ⚠️ more components (Redis, Celery) |
