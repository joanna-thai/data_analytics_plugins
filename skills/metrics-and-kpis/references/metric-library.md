# Metric library (SQL)

Reference implementations of common cross-industry metrics. Written in
Snowflake/Postgres/DuckDB-style SQL; dialect notes at the end. Table and column
names are placeholders — map them to the project's models (see `DATA_CONTEXT.md`).

Assumed tables:

```
events(user_id, event_name, event_ts)              -- product activity, UTC
users(user_id, signup_ts, is_internal)
subscriptions_mrr(account_id, month, mrr)          -- one row per account per month, month = first day
orders(order_id, customer_id, order_ts, status, gross_amount, discount_amount, refund_amount, tax_amount)
order_items(order_id, sku, qty, unit_price)
marketing_spend(month, channel, spend)
customers(customer_id, first_order_ts, acquisition_channel)
inventory_daily(snapshot_date, sku, on_hand_value)
cogs_daily(date, sku, cogs)
order_lines(order_id, line_id, promised_date, delivered_ts, qty_ordered, qty_delivered)
survey_responses(response_id, respondent_id, submitted_ts, score)    -- NPS 0–10 / CSAT 1–5
```

Contents: [Engagement](#engagement-dau--wau--mau--stickiness) · [Retention](#retention) ·
[Churn](#churn) · [MRR / ARR](#mrr--arr-movements) · [LTV](#customer-lifetime-value-ltv) ·
[CAC & payback](#cac-and-payback) · [Funnels](#conversion-funnel) ·
[Commerce](#commerce-gmv-net-revenue-aov) · [NPS / CSAT](#nps-and-csat) ·
[Inventory turns](#inventory-turns) · [OTIF](#otif) · [Dialect notes](#dialect-notes)

---

## Engagement: DAU / WAU / MAU / stickiness

Define "active" explicitly (qualifying events only — exclude passive events such as push received).

```sql
WITH activity AS (                     -- one row per user per active day
  SELECT DISTINCT e.user_id, CAST(e.event_ts AS DATE) AS activity_date
  FROM events e
  JOIN users u USING (user_id)
  WHERE u.is_internal = FALSE
    AND e.event_name IN ('session_start', 'item_viewed', 'purchase')   -- qualifying events
),
calendar AS (
  SELECT DISTINCT activity_date AS d FROM activity
)
SELECT
  c.d,
  COUNT(DISTINCT CASE WHEN a.activity_date = c.d THEN a.user_id END)                              AS dau,
  COUNT(DISTINCT CASE WHEN a.activity_date >  c.d - INTERVAL '7 days'  THEN a.user_id END)        AS wau,  -- trailing 7d incl. today
  COUNT(DISTINCT CASE WHEN a.activity_date >  c.d - INTERVAL '28 days' THEN a.user_id END)        AS mau28,
  COUNT(DISTINCT CASE WHEN a.activity_date = c.d THEN a.user_id END) * 1.0
    / NULLIF(COUNT(DISTINCT CASE WHEN a.activity_date > c.d - INTERVAL '28 days' THEN a.user_id END), 0) AS stickiness_dau_mau
FROM calendar c
JOIN activity a
  ON a.activity_date <= c.d AND a.activity_date > c.d - INTERVAL '28 days'
GROUP BY c.d
ORDER BY c.d;
```

For large tables, pre-aggregate `activity` into a daily user table (or use
HyperLogLog sketches: `HLL` in Snowflake, `HLL_COUNT` in BigQuery,
`approx_count_distinct` in Databricks) rather than rescanning 28 days per day.

## Retention

Classic N-week retention by signup cohort (active in week N exactly):

```sql
WITH cohorts AS (
  SELECT user_id, DATE_TRUNC('week', signup_ts) AS cohort_week
  FROM users WHERE is_internal = FALSE
),
activity AS (
  SELECT DISTINCT user_id, DATE_TRUNC('week', event_ts) AS active_week
  FROM events
),
cohort_size AS (
  SELECT cohort_week, COUNT(*) AS n_users FROM cohorts GROUP BY 1
)
SELECT
  c.cohort_week,
  DATEDIFF('week', c.cohort_week, a.active_week)          AS week_number,
  COUNT(DISTINCT a.user_id)                               AS retained_users,
  COUNT(DISTINCT a.user_id) * 1.0 / MAX(s.n_users)        AS retention_rate
FROM cohorts c
JOIN activity a      ON a.user_id = c.user_id AND a.active_week >= c.cohort_week
JOIN cohort_size s   ON s.cohort_week = c.cohort_week
GROUP BY 1, 2
ORDER BY 1, 2;
```

* Exclude cells where `cohort_week + week_number` is the current (incomplete) week.
* Rolling ("unbounded") retention: count users whose **last** activity week ≥ N.
* Compare cohorts only at equal age (right-censoring).

## Churn

**Logo (customer) churn**, monthly, from an MRR snapshot table:

```sql
WITH m AS (
  SELECT account_id, month, mrr,
         LEAD(mrr) OVER (PARTITION BY account_id ORDER BY month) AS next_mrr,
         LEAD(month) OVER (PARTITION BY account_id ORDER BY month) AS next_month
  FROM subscriptions_mrr
),
agg AS (
  SELECT
    month,
    SUM(CASE WHEN mrr > 0 THEN 1 ELSE 0 END)                                     AS customers_start,
    SUM(CASE WHEN mrr > 0
              AND (next_month IS NULL OR next_month <> month + INTERVAL '1 month'
                   OR COALESCE(next_mrr, 0) = 0) THEN 1 ELSE 0 END)              AS churned_customers
  FROM m
  WHERE month < DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month'   -- next month must be observed
  GROUP BY month
)
SELECT month, customers_start, churned_customers,
       churned_customers * 1.0 / NULLIF(customers_start, 0) AS logo_churn_rate
FROM agg
ORDER BY month;
```

The table must contain explicit zero-MRR rows **or** the gap check above detects
missing months (a customer whose rows simply stop is counted as churned).

**Revenue churn** = churned MRR ÷ start MRR; **gross revenue churn** includes
contraction. Report logo and revenue churn together — they diverge when small
customers churn and large ones stay.

## MRR / ARR movements

```sql
WITH m AS (
  SELECT account_id, month, mrr,
         COALESCE(LAG(mrr) OVER (PARTITION BY account_id ORDER BY month), 0) AS prev_mrr,
         MAX(CASE WHEN mrr > 0 THEN 1 ELSE 0 END)
           OVER (PARTITION BY account_id ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS was_customer_before
  FROM subscriptions_mrr        -- must include a row with mrr = 0 in the month after cancellation
)
SELECT
  month,
  SUM(mrr)                                                                              AS ending_mrr,
  SUM(CASE WHEN prev_mrr = 0 AND mrr > 0 AND COALESCE(was_customer_before,0) = 0 THEN mrr END) AS new_mrr,
  SUM(CASE WHEN prev_mrr = 0 AND mrr > 0 AND was_customer_before = 1 THEN mrr END)      AS reactivation_mrr,
  SUM(CASE WHEN prev_mrr > 0 AND mrr > prev_mrr THEN mrr - prev_mrr END)               AS expansion_mrr,
  -SUM(CASE WHEN prev_mrr > 0 AND mrr > 0 AND mrr < prev_mrr THEN prev_mrr - mrr END)  AS contraction_mrr,
  -SUM(CASE WHEN prev_mrr > 0 AND mrr = 0 THEN prev_mrr END)                            AS churned_mrr,
  12 * SUM(mrr)                                                                          AS ending_arr
FROM m
GROUP BY month
ORDER BY month;
```

Check: `ending_mrr(t) = ending_mrr(t−1) + new + reactivation + expansion + contraction + churned`.

**NRR / GRR** (trailing 12 months, cohort = customers 12 months ago):

```sql
WITH base AS (SELECT account_id, mrr AS start_mrr FROM subscriptions_mrr
              WHERE month = DATE '2025-01-01' AND mrr > 0),
cur  AS (SELECT account_id, mrr AS end_mrr FROM subscriptions_mrr
              WHERE month = DATE '2026-01-01')
SELECT
  SUM(COALESCE(c.end_mrr, 0)) / SUM(b.start_mrr)                         AS nrr,
  SUM(LEAST(COALESCE(c.end_mrr, 0), b.start_mrr)) / SUM(b.start_mrr)     AS grr
FROM base b LEFT JOIN cur c USING (account_id);
```

## Customer lifetime value (LTV)

Prefer **empirical cohort LTV** (cumulative margin per acquired customer by age)
over formula LTV.

```sql
WITH first_order AS (
  SELECT customer_id, DATE_TRUNC('month', MIN(order_ts)) AS cohort_month
  FROM orders WHERE status = 'completed' GROUP BY 1
),
rev AS (
  SELECT f.cohort_month,
         DATEDIFF('month', f.cohort_month, DATE_TRUNC('month', o.order_ts)) AS age_month,
         SUM(o.gross_amount - o.discount_amount - o.refund_amount) * 0.40   AS gross_margin   -- 40% margin assumption: replace
  FROM orders o JOIN first_order f USING (customer_id)
  WHERE o.status = 'completed'
  GROUP BY 1, 2
),
sizes AS (SELECT cohort_month, COUNT(*) AS customers FROM first_order GROUP BY 1)
SELECT r.cohort_month, r.age_month,
       SUM(r.gross_margin) OVER (PARTITION BY r.cohort_month ORDER BY r.age_month) / s.customers AS cumulative_ltv
FROM rev r JOIN sizes s USING (cohort_month)
ORDER BY 1, 2;
```

Formula (subscription, steady state): `LTV ≈ ARPA × gross margin % ÷ monthly revenue churn`.
Only use when churn is stable; cap the horizon (e.g. 36–60 months) and discount if material.

## CAC and payback

```sql
WITH new_customers AS (
  SELECT DATE_TRUNC('month', first_order_ts) AS month, acquisition_channel AS channel, COUNT(*) AS n_new
  FROM customers GROUP BY 1, 2
)
SELECT s.month, s.channel,
       s.spend / NULLIF(n.n_new, 0) AS paid_cac
FROM marketing_spend s
LEFT JOIN new_customers n ON n.month = s.month AND n.channel = s.channel;
```

* **Blended CAC** = all S&M cost ÷ all new customers; **paid CAC** = paid media ÷ paid-attributed customers.
* **Payback months** = CAC ÷ (monthly gross margin per new customer); empirically:
  first age_month where cumulative cohort LTV ≥ CAC.
* State the attribution model — channel CAC inherits all attribution caveats.

## Conversion funnel

Strict, ordered funnel within 7 days of first step:

```sql
WITH steps AS (
  SELECT user_id,
         MIN(CASE WHEN event_name = 'view_product' THEN event_ts END) AS t1,
         MIN(CASE WHEN event_name = 'add_to_cart'  THEN event_ts END) AS t2_any,
         MIN(CASE WHEN event_name = 'checkout'     THEN event_ts END) AS t3_any,
         MIN(CASE WHEN event_name = 'purchase'     THEN event_ts END) AS t4_any
  FROM events
  WHERE event_ts >= DATE '2026-11-01' AND event_ts < DATE '2026-12-01'
  GROUP BY user_id
)
SELECT
  COUNT(t1)                                                                         AS viewed,
  COUNT(CASE WHEN t2_any >= t1 AND t2_any < t1 + INTERVAL '7 days' THEN 1 END)      AS added,
  COUNT(CASE WHEN t3_any >= t2_any AND t2_any >= t1
              AND t3_any < t1 + INTERVAL '7 days' THEN 1 END)                       AS checked_out,
  COUNT(CASE WHEN t4_any >= t3_any AND t3_any >= t2_any AND t2_any >= t1
              AND t4_any < t1 + INTERVAL '7 days' THEN 1 END)                       AS purchased
FROM steps;
```

Using first occurrence per step is an approximation; for exact ordering with
repeats use `MATCH_RECOGNIZE` (Snowflake, Oracle, Trino) or a window-based
sequence. Report step conversion **and** overall conversion; define the
conversion window.

## Commerce: GMV, net revenue, AOV

```sql
SELECT
  DATE_TRUNC('month', order_ts)                                                   AS month,
  SUM(gross_amount)                                                               AS gmv,
  SUM(gross_amount - discount_amount - refund_amount)                             AS net_revenue,   -- excl. tax already
  COUNT(DISTINCT order_id)                                                        AS orders,
  SUM(gross_amount - discount_amount - refund_amount) / NULLIF(COUNT(DISTINCT order_id), 0) AS aov,
  COUNT(DISTINCT customer_id)                                                     AS purchasing_customers
FROM orders
WHERE status IN ('completed', 'shipped', 'refunded')        -- placed & not cancelled
GROUP BY 1
ORDER BY 1;
```

* Units/AOV from `order_items` — aggregate items to order grain **before** joining to orders.
* Refunds attributed to order month here; finance may attribute to refund month — state it.
* Recent months understate refunds (not yet requested) — mark as provisional.

## NPS and CSAT

```sql
SELECT
  DATE_TRUNC('month', submitted_ts) AS month,
  COUNT(*)                                                                         AS responses,
  100.0 * (COUNT(CASE WHEN score >= 9 THEN 1 END) - COUNT(CASE WHEN score <= 6 THEN 1 END))
        / NULLIF(COUNT(*), 0)                                                       AS nps        -- −100..100
FROM survey_responses
WHERE score BETWEEN 0 AND 10
GROUP BY 1;
```

CSAT (1–5 scale) = % responses scoring 4 or 5. Always show **response count** and
response rate; NPS on < ~100 responses has a wide CI (bootstrap it).

## Inventory turns

```sql
WITH inv AS (
  SELECT DATE_TRUNC('month', snapshot_date) AS month, AVG(total_value) AS avg_inventory
  FROM (SELECT snapshot_date, SUM(on_hand_value) AS total_value FROM inventory_daily GROUP BY 1) d
  GROUP BY 1
),
c AS (SELECT DATE_TRUNC('month', date) AS month, SUM(cogs) AS cogs FROM cogs_daily GROUP BY 1)
SELECT c.month,
       c.cogs / NULLIF(inv.avg_inventory, 0)          AS monthly_turns,
       12 * c.cogs / NULLIF(inv.avg_inventory, 0)     AS annualised_turns,
       30 * inv.avg_inventory / NULLIF(c.cogs, 0)     AS days_inventory_outstanding
FROM c JOIN inv USING (month);
```

Value inventory at cost (same basis as COGS). Sum across SKUs per day **first**,
then average across days.

## OTIF

Line-level: on time = delivered on or before promised date; in full = delivered
quantity ≥ ordered quantity. An order is OTIF only if **all** its lines are.

```sql
WITH lines AS (
  SELECT order_id,
         CASE WHEN CAST(delivered_ts AS DATE) <= promised_date THEN 1 ELSE 0 END AS on_time,
         CASE WHEN qty_delivered >= qty_ordered THEN 1 ELSE 0 END                 AS in_full
  FROM order_lines
  WHERE promised_date < CURRENT_DATE            -- only lines already due
)
SELECT
  AVG(on_time * in_full * 1.0)                                       AS line_otif,
  (SELECT AVG(ok * 1.0) FROM (SELECT MIN(on_time * in_full) AS ok FROM lines GROUP BY order_id) o) AS order_otif
FROM lines;
```

Undelivered lines past due have `delivered_ts IS NULL` → `on_time = 0` (correct:
late). Align time zones of promise and delivery scan.

---

## Dialect notes

| Need | Snowflake | BigQuery | Databricks | Postgres | T-SQL | DuckDB |
|------|-----------|----------|------------|----------|-------|--------|
| Truncate date | `DATE_TRUNC('month', ts)` | `DATE_TRUNC(ts, MONTH)` / `TIMESTAMP_TRUNC` | `DATE_TRUNC('MONTH', ts)` | `DATE_TRUNC('month', ts)` | `DATETRUNC(month, ts)` (2022+) | `DATE_TRUNC('month', ts)` |
| Date diff | `DATEDIFF('week', a, b)` | `DATE_DIFF(b, a, WEEK)` | `DATEDIFF(WEEK, a, b)` / `months_between` | `(b - a)` / `AGE` / `EXTRACT` | `DATEDIFF(week, a, b)` | `DATE_DIFF('week', a, b)` |
| Interval | `ts - INTERVAL '7 days'` | `DATE_SUB(d, INTERVAL 7 DAY)` | `d - INTERVAL 7 DAYS` | `ts - INTERVAL '7 days'` | `DATEADD(day, -7, d)` | `ts - INTERVAL 7 DAY` |
| `COUNT(*) FILTER (WHERE …)` | no → `COUNT_IF(...)` | no → `COUNTIF(...)` | `COUNT_IF` / `FILTER` | yes | no → `SUM(CASE …)` | yes |
| Safe divide | `DIV0NULL(a,b)` / `NULLIF` | `SAFE_DIVIDE(a,b)` | `try_divide(a,b)` | `a / NULLIF(b,0)` | `a / NULLIF(b,0)` | `a / NULLIF(b,0)` |
| Integer division risk | no | no | no | **yes** (`int/int`) — cast | **yes** — multiply by `1.0` | no (`/` is float) |

Translate mechanically with `sqlglot` when available:
`python3 -c "import sqlglot; print(sqlglot.transpile(open('q.sql').read(), read='snowflake', write='bigquery')[0])"`
— then review the result; translation is not always semantics-preserving.
