# Investigation checklist & SQL snippets

SQL in Snowflake/Postgres/DuckDB style; adapt date functions to the project's
`sql_dialect` (see the dialect table in `skills/metrics-and-kpis/references/metric-library.md`).

## A. Is the data complete and fresh?

```sql
-- Daily row counts and latest timestamp for the last 35 days vs a trailing baseline
WITH daily AS (
  SELECT CAST(event_ts AS DATE) AS d, COUNT(*) AS n_rows, COUNT(DISTINCT user_id) AS n_users,
         MAX(event_ts) AS max_ts
  FROM events
  WHERE event_ts >= CURRENT_DATE - INTERVAL '35 days'
  GROUP BY 1
)
SELECT d, n_rows, n_users, max_ts,
       n_rows * 1.0 / AVG(n_rows) OVER (ORDER BY d ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING) AS ratio_to_trailing_avg
FROM daily ORDER BY d;
```

Red flags: ratio < 0.7 or > 1.3 without a known reason; `max_ts` far from day end
on a closed day; a day missing entirely.

Also check: load/ingestion timestamp vs event timestamp (late arrivals), dbt
run results / orchestration logs for the period, source-system status pages.

## B. Did the definition or tracking change?

- `git log -p --since=<date> -- models/<metric_model>.sql models/**/<metric>.yml`
- BI: measure/dashboard version history, filter changes.
- Event volume by event name × platform × app version × day — new/missing event names.
- Data contracts / schema changes: new nullable columns, renamed enums
  (`'Completed'` → `'completed'`), new status values not in the filter list.

```sql
-- New or vanished category values between periods (enum drift)
SELECT status,
       COUNT(CASE WHEN order_ts <  DATE '2026-11-17' THEN 1 END) AS before_n,
       COUNT(CASE WHEN order_ts >= DATE '2026-11-17' THEN 1 END) AS after_n
FROM orders
WHERE order_ts >= DATE '2026-11-03' AND order_ts < DATE '2026-12-01'
GROUP BY status ORDER BY status;
```

## C. Duplicates and grain

```sql
SELECT order_id, COUNT(*) AS n
FROM orders
WHERE order_ts >= DATE '2026-11-01'
GROUP BY order_id HAVING COUNT(*) > 1
ORDER BY n DESC LIMIT 20;
```

## D. Calendar & seasonality

- Compare to the **same weekdays** (e.g. last 4 same-weekdays average) and same period last year
  (align by weekday: 364 days back, not 365).
- Holiday calendars per country (Easter, Lunar New Year, Ramadan, Black Friday shift).
- Month-length effects: normalise monthly totals per day when comparing Feb vs Mar.
- DST weeks: hourly data has a missing/duplicated hour.
- Payday / end-of-month / end-of-quarter (B2B sales) cycles.

Quick "is it unusual?" baseline:

```sql
WITH w AS (
  SELECT DATE_TRUNC('week', order_ts) AS wk, SUM(net_amount) AS revenue
  FROM orders GROUP BY 1
), chg AS (
  SELECT wk, revenue, revenue / LAG(revenue) OVER (ORDER BY wk) - 1 AS wow
  FROM w
)
SELECT wk, revenue, wow,
       (wow - AVG(wow) OVER (ORDER BY wk ROWS BETWEEN 26 PRECEDING AND 1 PRECEDING))
       / NULLIF(STDDEV(wow) OVER (ORDER BY wk ROWS BETWEEN 26 PRECEDING AND 1 PRECEDING), 0) AS z_score
FROM chg ORDER BY wk DESC LIMIT 12;
```

|z| > 2–3 suggests a real anomaly; for strongly seasonal series use a
seasonal-naive or STL baseline instead.

## E. Sweep query template (feeds `contribution_analysis.py`)

```sql
-- One row per period × dimension combination; numerator & denominator kept separate
SELECT
  TO_CHAR(DATE_TRUNC('week', s.session_ts), 'YYYY-MM-DD') AS week,
  s.platform,
  s.country,
  s.channel,
  CASE WHEN s.is_new_user THEN 'new' ELSE 'returning' END AS user_type,
  COUNT(DISTINCT s.session_id)                         AS sessions,
  COUNT(DISTINCT o.order_id)                           AS orders
FROM sessions s
LEFT JOIN orders o ON o.session_id = s.session_id
WHERE s.session_ts >= DATE '2026-11-10' AND s.session_ts < DATE '2026-11-24'
GROUP BY 1, 2, 3, 4, 5;
```

Export to CSV (warehouse UI, `COPY INTO`, `bq query --format=csv`, `duckdb -csv`,
or pandas `to_csv`) then run:

```bash
python3 skills/metric-investigation/scripts/contribution_analysis.py sweep.csv \
  --period-col week --base 2026-11-10 --compare 2026-11-17 \
  --numerator orders --denominator sessions --format markdown
```

Note: the script sums rows per segment, so `COUNT(DISTINCT …)` values summed across
other dimensions can double count users who appear in several combinations.
Prefer additive measures (sessions, orders, revenue) for the sweep, or export one
query per dimension for distinct counts.

## F. Drill-down discipline

1. Level 1: sweep all dimensions → pick the most concentrated *and* plausible.
2. Level 2: filter to that segment, sweep remaining dimensions.
3. Level 3 max. Then look for the mechanism (release, campaign, outage, price change).
4. Validate with an independent source (server logs vs client events, finance vs product data).

## G. Write-up checklist

- [ ] Headline answer with size of effect and % explained
- [ ] Ruled-out causes listed
- [ ] Chart: daily series with event annotations; bar chart of contributions
- [ ] Confidence level and remaining uncertainty
- [ ] Action + owner; monitoring to confirm recovery
- [ ] Hypothesis log in appendix
