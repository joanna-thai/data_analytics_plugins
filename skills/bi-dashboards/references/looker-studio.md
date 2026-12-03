# Looker Studio reference

Free Google BI tool; best with BigQuery, Google Sheets, GA4, Google Ads.

## Data sources

* Prefer a **BigQuery view or table at dashboard grain** over connecting raw
  tables; use *custom query* with parameters only when needed.
* Date range control maps to `@DS_START_DATE` / `@DS_END_DATE` in BigQuery custom
  queries (enable "date range parameters"); filter the partition column so the
  query prunes partitions:
  ```sql
  SELECT * FROM analytics.daily_kpis
  WHERE event_date BETWEEN PARSE_DATE('%Y%m%d', @DS_START_DATE)
                       AND PARSE_DATE('%Y%m%d', @DS_END_DATE)
  ```
* Credentials: *Owner's credentials* (viewers see what the owner sees) vs
  *Viewer's credentials* (row-level access enforced by BigQuery) — choose deliberately.
* Turn on data freshness (cache) settings appropriate to cost; BigQuery BI Engine
  accelerates repeated dashboard queries.

## Calculated fields

```text
SUM(revenue) / COUNT_DISTINCT(order_id)                         -- AOV (aggregate ratio)
CASE WHEN country IN ("US","CA") THEN "North America" ELSE "RoW" END
DATETIME_TRUNC(order_ts, MONTH)
SAFE_DIVIDE(SUM(conversions), SUM(sessions))                    -- if supported; else NULLIF logic
```
Field-level aggregation: set *Default aggregation* to *Auto* for ratio fields so
they recompute per dimension, not summed.

## Blending

Blends are left outer joins on join keys, performed in the tool, limited to 5
sources — fine for small aggregates (e.g. spend + revenue by date/campaign);
for anything larger join in BigQuery instead.

## Design tips

* Use *Scorecard* with comparison date range for KPI deltas.
* Report-level filters and controls in a header band; page-level for specific views.
* Theme: set colors to the project's palette; enable "Compact numbers".
* Use the *Optional metrics* / *metric selector* to let users switch measures.
* Share via view-only links, scheduled email delivery, or embed.
* No version control: document data sources and calc fields in the report's
  description page and keep SQL in the repo.
