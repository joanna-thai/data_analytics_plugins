# Check catalogue (SQL + pandas)

Each SQL check returns **failing rows** (0 rows = pass). Wrap with
`SELECT COUNT(*) FROM (...)` for a metric. `df` is a pandas DataFrame.

## Completeness

Not null:
```sql
SELECT * FROM <t> WHERE <col> IS NULL LIMIT 100;
```
```python
failing = df[df[col].isna()]
```

Row count within band (vs. trailing 28-day same-weekday median):
```sql
WITH daily AS (
  SELECT CAST(<ts> AS DATE) AS d, COUNT(*) AS n FROM <t>
  WHERE <ts> >= CURRENT_DATE - 56 GROUP BY 1
), ref AS (
  SELECT d, n,
         MEDIAN(n) OVER (PARTITION BY EXTRACT(DOW FROM d)   -- Snowflake/DuckDB/Databricks MEDIAN; Postgres: use percentile_cont in a subquery
                         ORDER BY d ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS ref_n
  FROM daily
)
SELECT * FROM ref
WHERE d = CURRENT_DATE - 1 AND (n < 0.7 * ref_n OR n > 1.3 * ref_n);
```

Missing dates in a series:
```sql
-- Postgres/DuckDB: generate_series; Snowflake: GENERATOR + DATEADD; BigQuery: UNNEST(GENERATE_DATE_ARRAY(...))
SELECT g.d
FROM generate_series(DATE '2024-01-01', CURRENT_DATE - 1, INTERVAL 1 DAY) AS g(d)
LEFT JOIN (SELECT DISTINCT CAST(<ts> AS DATE) AS d FROM <t>) x ON x.d = g.d
WHERE x.d IS NULL;
```
```python
full = pd.date_range(df[ts].min().normalize(), df[ts].max().normalize(), freq="D")
missing = full.difference(pd.to_datetime(df[ts]).dt.normalize().unique())
```

## Uniqueness

```sql
SELECT <k1>, <k2>, COUNT(*) AS n FROM <t> GROUP BY <k1>, <k2> HAVING COUNT(*) > 1;
```
```python
dupes = df[df.duplicated(subset=[k1, k2], keep=False)]
```
SCD2 / snapshots — unique per validity window: add `WHERE is_current` or include `valid_from` in the key.

## Validity

Accepted values:
```sql
SELECT <col>, COUNT(*) FROM <t>
WHERE <col> NOT IN ('a', 'b', 'c') OR <col> IS NULL
GROUP BY 1;
```
```python
bad = df[~df[col].isin(["a", "b", "c"])]
```

Range / sign:
```sql
SELECT * FROM <t> WHERE <amount> < 0 OR <amount> > 1e7;
```

Pattern (dialects differ):
```sql
-- Snowflake:  NOT REGEXP_LIKE(email, '^[^@]+@[^@]+\\.[^@]+$')
-- BigQuery:   NOT REGEXP_CONTAINS(email, r'^[^@]+@[^@]+\.[^@]+$')
-- Postgres:   email !~ '^[^@]+@[^@]+\.[^@]+$'
-- Databricks: NOT email RLIKE '^[^@]+@[^@]+\\.[^@]+$'
-- T-SQL: no regex before SQL Server 2025 — use LIKE '%_@_%._%' or CLR
```
```python
bad = df[~df["email"].astype("string").str.fullmatch(r"[^@]+@[^@]+\.[^@]+", na=False)]
```

Parsable types (stored as text):
```sql
-- Snowflake: TRY_TO_NUMBER / TRY_TO_DATE; BigQuery: SAFE_CAST; T-SQL: TRY_CAST; Databricks: try_cast
SELECT * FROM <t> WHERE <txt> IS NOT NULL AND TRY_CAST(<txt> AS DATE) IS NULL;
```

Future dates:
```sql
SELECT * FROM <t> WHERE <event_ts> > CURRENT_TIMESTAMP + INTERVAL '1' HOUR;
```

## Consistency

Referential integrity (anti-join — NULL-safe):
```sql
SELECT c.* FROM <child> c
LEFT JOIN <parent> p ON c.<fk> = p.<pk>
WHERE c.<fk> IS NOT NULL AND p.<pk> IS NULL;
```
```python
orphans = child[~child[fk].isin(parent[pk]) & child[fk].notna()]
```

Cross-column logic:
```sql
SELECT * FROM <t> WHERE <end_at> < <start_at>;
SELECT * FROM <t> WHERE status = 'shipped' AND shipped_at IS NULL;
```

Header equals sum of lines:
```sql
SELECT o.order_id, o.total, SUM(l.qty * l.unit_price) AS line_total
FROM orders o JOIN order_lines l USING (order_id)
GROUP BY o.order_id, o.total
HAVING ABS(o.total - SUM(l.qty * l.unit_price)) > 0.01;
```

## Timeliness

```sql
SELECT MAX(<loaded_at>) AS last_load,
       DATEDIFF('hour', MAX(<loaded_at>), CURRENT_TIMESTAMP) AS hours_stale  -- Snowflake/Databricks
       -- BigQuery: TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), MAX(x), HOUR); Postgres: EXTRACT(EPOCH FROM now() - MAX(x))/3600
FROM <t>
HAVING DATEDIFF('hour', MAX(<loaded_at>), CURRENT_TIMESTAMP) > 24;
```
```python
hours_stale = (pd.Timestamp.now(tz="UTC") - pd.to_datetime(df[ts], utc=True).max()).total_seconds() / 3600
```

## Distribution drift (metric-level)

```sql
-- share of a category today vs trailing 28 days
WITH t AS (
  SELECT CAST(<ts> AS DATE) d, <cat> c, COUNT(*) n FROM <t>
  WHERE <ts> >= CURRENT_DATE - 29 GROUP BY 1, 2
), s AS (
  SELECT d, c, n * 1.0 / SUM(n) OVER (PARTITION BY d) AS share FROM t
)
SELECT c,
       AVG(CASE WHEN d = CURRENT_DATE - 1 THEN share END) AS share_yday,
       AVG(CASE WHEN d < CURRENT_DATE - 1 THEN share END) AS share_ref
FROM s GROUP BY c
HAVING ABS(AVG(CASE WHEN d = CURRENT_DATE - 1 THEN share END)
         - AVG(CASE WHEN d < CURRENT_DATE - 1 THEN share END)) > 0.05;
```
For numeric drift use PSI (population stability index): PSI < 0.1 stable, 0.1–0.25 moderate, > 0.25 major shift.
