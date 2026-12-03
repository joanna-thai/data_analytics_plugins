# Analytical SQL patterns

Each pattern states its grain. Examples default to **ANSI-ish SQL that runs on
Snowflake / BigQuery / Databricks / DuckDB**; dialect-specific lines are labelled.
See [dialects.md](dialects.md) for function equivalents (`DATE_TRUNC`, `DATEDIFF`…).

Contents: dedupe · top-N per group · running totals · period-over-period ·
cohorts & retention · funnels · sessionization · gaps & islands · date spine ·
pivot/unpivot · SCD2 as-of joins · median/percentiles · ratio metrics

---

## 1. Dedupe — keep the latest row per key

Grain: one row per `order_id`.

```sql
-- Snowflake / BigQuery / Databricks / DuckDB
SELECT *
FROM raw_orders
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id
                           ORDER BY updated_at DESC, _loaded_at DESC) = 1;
```

```sql
-- Postgres / Redshift / T-SQL (no QUALIFY)
WITH ranked AS (
  SELECT o.*,
         ROW_NUMBER() OVER (PARTITION BY order_id
                            ORDER BY updated_at DESC, _loaded_at DESC) AS rn
  FROM raw_orders o
)
SELECT * FROM ranked WHERE rn = 1;   -- T-SQL: list columns, drop rn
```

```sql
-- Postgres only: DISTINCT ON
SELECT DISTINCT ON (order_id) *
FROM raw_orders
ORDER BY order_id, updated_at DESC;
```

Always add a tiebreaker column — otherwise results are non-deterministic.

## 2. Top-N per group

Grain: up to 3 rows per `category`.

```sql
SELECT category, product_id, revenue
FROM product_revenue
QUALIFY DENSE_RANK() OVER (PARTITION BY category ORDER BY revenue DESC) <= 3;
```

`ROW_NUMBER` = exactly N, `RANK` = ties share rank with gaps, `DENSE_RANK` = ties
share rank without gaps (may return > N rows).

## 3. Running totals & moving averages

Grain: one row per `day`.

```sql
SELECT day,
       revenue,
       SUM(revenue) OVER (ORDER BY day
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS revenue_cum,
       AVG(revenue) OVER (ORDER BY day
                          ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)         AS revenue_7d_avg
FROM daily_revenue;
```

A 7-row window is only a 7-*day* window if every day exists — build a date spine
first (pattern 9) or use a `RANGE BETWEEN INTERVAL '6' DAY PRECEDING AND CURRENT ROW`
frame (Snowflake/Postgres/DuckDB/Databricks; BigQuery needs `RANGE` over a
numeric like `UNIX_DATE(day)`).

## 4. Period-over-period (MoM, YoY, same-day-last-week)

Grain: one row per `month`.

```sql
WITH monthly AS (
  SELECT DATE_TRUNC('month', order_date) AS month,     -- BigQuery: DATE_TRUNC(order_date, MONTH)
         SUM(net_revenue)               AS revenue
  FROM fct_orders
  GROUP BY 1
)
SELECT month,
       revenue,
       LAG(revenue, 1)  OVER (ORDER BY month) AS revenue_prev_month,
       LAG(revenue, 12) OVER (ORDER BY month) AS revenue_prev_year,
       revenue / NULLIF(LAG(revenue, 12) OVER (ORDER BY month), 0) - 1 AS yoy_growth
FROM monthly;
```

`LAG(…, 12)` is wrong if months are missing. Safer: self-join on
`m.month = DATEADD(year, 1, p.month)`. For retail, compare **like-for-like**
weeks (52/53-week fiscal years) and same weekday (`LAG(…, 7)` on a daily spine).
Exclude the current partial period or compare month-to-date with the same
number of days last year.

## 5. Cohorts & retention

Grain: one row per `cohort_month` × `months_since_first`.

```sql
WITH first_order AS (
  SELECT customer_id, DATE_TRUNC('month', MIN(order_date)) AS cohort_month
  FROM fct_orders
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT customer_id, DATE_TRUNC('month', order_date) AS activity_month
  FROM fct_orders
),
cohort_activity AS (
  SELECT f.cohort_month,
         DATEDIFF('month', f.cohort_month, a.activity_month) AS months_since_first,
         -- BigQuery: DATE_DIFF(a.activity_month, f.cohort_month, MONTH)
         -- Postgres: (EXTRACT(YEAR FROM age(a.activity_month, f.cohort_month))*12
         --           + EXTRACT(MONTH FROM age(a.activity_month, f.cohort_month)))::int
         a.customer_id
  FROM first_order f
  JOIN activity a USING (customer_id)
)
SELECT cohort_month,
       months_since_first,
       COUNT(DISTINCT customer_id) AS active_customers,
       COUNT(DISTINCT customer_id) * 1.0
         / FIRST_VALUE(COUNT(DISTINCT customer_id))
             OVER (PARTITION BY cohort_month ORDER BY months_since_first) AS retention_rate
FROM cohort_activity
GROUP BY cohort_month, months_since_first
ORDER BY 1, 2;
```

Variants: **unbounded retention** ("active in month N *or later*") for churn
curves; **revenue retention** (NRR) = sum revenue in month N / revenue in month 0.
Right-censoring: recent cohorts have fewer observed months — don't average
across cohorts with different ages without masking.

## 6. Funnels (ordered steps within a window)

Grain: one row per step.

```sql
WITH steps AS (
  SELECT user_id,
         MIN(CASE WHEN event_name = 'view_product' THEN event_ts END) AS t_view,
         MIN(CASE WHEN event_name = 'add_to_cart'  THEN event_ts END) AS t_cart,
         MIN(CASE WHEN event_name = 'purchase'     THEN event_ts END) AS t_purchase
  FROM events
  WHERE event_ts >= '2024-06-01' AND event_ts < '2024-07-01'
  GROUP BY user_id
)
SELECT COUNT(t_view)                                                   AS viewed,
       COUNT(CASE WHEN t_cart > t_view THEN 1 END)                     AS carted,
       COUNT(CASE WHEN t_purchase > t_cart AND t_cart > t_view THEN 1 END) AS purchased
FROM steps;
```

This is a simplified "first occurrence" funnel. For strict ordering where a user
may repeat steps, use `MIN(t_cart) WHERE t_cart > t_view` via a join or
`MATCH_RECOGNIZE` (Snowflake). Define the conversion window explicitly
(e.g. purchase within 7 days of view).

## 7. Sessionization (30-minute inactivity gap)

Grain: one row per event, with `session_id`.

```sql
WITH gaps AS (
  SELECT user_id, event_ts,
         CASE WHEN LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts) IS NULL
                OR DATEDIFF('minute',
                            LAG(event_ts) OVER (PARTITION BY user_id ORDER BY event_ts),
                            event_ts) > 30
              THEN 1 ELSE 0 END AS is_new_session
  FROM events
)
SELECT user_id, event_ts,
       user_id || '-' || CAST(SUM(is_new_session) OVER (PARTITION BY user_id ORDER BY event_ts
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS VARCHAR) AS session_id
FROM gaps;
-- BigQuery: TIMESTAMP_DIFF(event_ts, LAG(...), MINUTE); CONCAT(user_id, '-', CAST(... AS STRING))
-- Postgres: EXTRACT(EPOCH FROM event_ts - LAG(...)) / 60
```

## 8. Gaps & islands (consecutive streaks)

Grain: one row per `user_id` × streak.

```sql
WITH days AS (
  SELECT DISTINCT user_id, CAST(event_ts AS DATE) AS d FROM events
),
grp AS (
  SELECT user_id, d,
         DATEADD('day', -ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY d), d) AS island
         -- BigQuery: DATE_SUB(d, INTERVAL ROW_NUMBER() OVER (...) DAY)
         -- Postgres/DuckDB: d - CAST(ROW_NUMBER() OVER (...) AS INT)
  FROM days
)
SELECT user_id, MIN(d) AS streak_start, MAX(d) AS streak_end, COUNT(*) AS streak_days
FROM grp
GROUP BY user_id, island;
```

## 9. Date spine (fill missing days with zero)

```sql
-- Snowflake
SELECT DATEADD('day', SEQ4(), '2024-01-01'::DATE) AS day
FROM TABLE(GENERATOR(ROWCOUNT => 366));
-- (SEQ4 can have gaps in theory; ROW_NUMBER() OVER (ORDER BY SEQ4()) - 1 is strictly gap-free)

-- BigQuery
SELECT day FROM UNNEST(GENERATE_DATE_ARRAY('2024-01-01', '2024-12-31')) AS day;

-- Postgres / DuckDB
SELECT CAST(g AS DATE) AS day FROM generate_series(DATE '2024-01-01', DATE '2024-12-31', INTERVAL '1 day') AS t(g);

-- Databricks
SELECT explode(sequence(DATE'2024-01-01', DATE'2024-12-31', INTERVAL 1 DAY)) AS day;
```

Then `spine LEFT JOIN facts` and `COALESCE(metric, 0)`. In dbt use
`dbt_utils.date_spine`.

## 10. Pivot / unpivot

Portable conditional aggregation (works everywhere, preferred for readability):

```sql
SELECT region,
       SUM(CASE WHEN channel = 'web'    THEN revenue ELSE 0 END) AS web,
       SUM(CASE WHEN channel = 'store'  THEN revenue ELSE 0 END) AS store,
       SUM(CASE WHEN channel = 'mobile' THEN revenue ELSE 0 END) AS mobile
FROM sales GROUP BY region;
```

Native: `PIVOT (SUM(revenue) FOR channel IN ('web','store','mobile'))` in
Snowflake, BigQuery, Databricks, T-SQL, DuckDB. Unpivot: `UNPIVOT` (same set) or
`CROSS JOIN LATERAL (VALUES ...)` in Postgres; `stack()` in Spark.

## 11. SCD Type 2 as-of join

Grain: one row per order with the customer attributes valid **at order time**.

```sql
SELECT o.order_id, o.order_ts, c.segment
FROM fct_orders o
LEFT JOIN dim_customer_history c
  ON  c.customer_id = o.customer_id
  AND o.order_ts >= c.valid_from
  AND o.order_ts <  COALESCE(c.valid_to, '9999-12-31');
```

Check that validity windows don't overlap (otherwise fan-out). DuckDB and
Snowflake also have `ASOF JOIN` (`MATCH_CONDITION` in Snowflake) for nearest-prior
lookups such as FX rates.

## 12. Median & percentiles

| Dialect | Median / p90 |
|---------|-------------|
| Snowflake | `MEDIAN(x)`, `PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY x)`, `APPROX_PERCENTILE(x, 0.9)` |
| BigQuery | `APPROX_QUANTILES(x, 100)[OFFSET(90)]`; exact: `PERCENTILE_CONT(x, 0.9) OVER ()` |
| Databricks | `median(x)`, `percentile(x, 0.9)`, `percentile_approx(x, 0.9)` |
| Postgres / Redshift | `PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY x)` |
| T-SQL | `PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY x) OVER (PARTITION BY ...)` (window only) |
| DuckDB | `median(x)`, `quantile_cont(x, 0.9)` |

## 13. Ratio metrics — aggregate the parts, then divide

```sql
-- correct: conversion = sum(conversions) / sum(sessions)
SELECT SUM(conversions) * 1.0 / NULLIF(SUM(sessions), 0) AS conversion_rate
FROM daily_channel_stats;
-- wrong: AVG(conversions / sessions)  -- unweighted mean of daily rates
```
