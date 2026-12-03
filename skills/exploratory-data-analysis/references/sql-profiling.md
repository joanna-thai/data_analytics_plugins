# SQL profiling queries by dialect

All queries are aggregate-only (safe for sensitive tables) and single-pass.
Replace `<table>`, `<col>`, `<key>`, `<date_col>`. On very large tables add a
partition filter or sample first.

## 1. Row count, grain check, time coverage (portable)

```sql
SELECT
    COUNT(*)                          AS n_rows,
    COUNT(DISTINCT <key>)             AS n_distinct_key,      -- = n_rows ⇒ key is unique
    COUNT(*) - COUNT(<key>)           AS n_null_key,
    MIN(<date_col>)                   AS min_date,
    MAX(<date_col>)                   AS max_date
FROM <table>;
```

Duplicate pattern drill-down:

```sql
SELECT <key>, COUNT(*) AS n
FROM <table>
GROUP BY <key>
HAVING COUNT(*) > 1
ORDER BY n DESC
LIMIT 20;
```

Rows per day (gaps / step changes / partial last day):

```sql
SELECT CAST(<date_col> AS DATE) AS d, COUNT(*) AS n
FROM <table>
GROUP BY 1
ORDER BY 1;
```

## 2. Per-column profile (generate one block per column)

Portable pattern — the agent should generate this with one `UNION ALL` branch
per column from `information_schema.columns`:

```sql
SELECT '<col>' AS column_name,
       COUNT(*) - COUNT(<col>)                  AS n_null,
       COUNT(DISTINCT <col>)                    AS n_distinct,
       CAST(MIN(<col>) AS VARCHAR)              AS min_val,
       CAST(MAX(<col>) AS VARCHAR)              AS max_val
FROM <table>
-- UNION ALL SELECT '<col2>', ...
;
```

Column list:

```sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = '<schema>' AND table_name = '<table>'
ORDER BY ordinal_position;
```

## 3. Numeric distribution

### Snowflake
```sql
SELECT
  MIN(<col>), APPROX_PERCENTILE(<col>, 0.01) AS p01,
  APPROX_PERCENTILE(<col>, 0.5) AS p50, APPROX_PERCENTILE(<col>, 0.99) AS p99,
  MAX(<col>), AVG(<col>), STDDEV(<col>),
  APPROX_COUNT_DISTINCT(<col>) AS approx_distinct,
  COUNT_IF(<col> < 0) AS n_negative, COUNT_IF(<col> = 0) AS n_zero
FROM <table> SAMPLE (1);   -- 1% Bernoulli sample for huge tables; drop for exact
```
Bonus: `SELECT * FROM TABLE(INFER_SCHEMA(...))` for staged files.

### BigQuery
```sql
SELECT
  MIN(<col>), MAX(<col>), AVG(<col>), STDDEV(<col>),
  APPROX_QUANTILES(<col>, 100)[OFFSET(1)]  AS p01,
  APPROX_QUANTILES(<col>, 100)[OFFSET(50)] AS p50,
  APPROX_QUANTILES(<col>, 100)[OFFSET(99)] AS p99,
  APPROX_COUNT_DISTINCT(<col>) AS approx_distinct,
  COUNTIF(<col> < 0) AS n_negative
FROM `<project>.<dataset>.<table>` TABLESAMPLE SYSTEM (1 PERCENT)
WHERE <partition_col> >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY);  -- prune partitions = less cost
```
Check bytes scanned with a dry run before running on big tables.

### Databricks / Spark SQL
```sql
SELECT
  MIN(<col>), MAX(<col>), AVG(<col>), STDDEV(<col>),
  PERCENTILE_APPROX(<col>, ARRAY(0.01, 0.5, 0.99)) AS pctls,
  APPROX_COUNT_DISTINCT(<col>) AS approx_distinct,
  COUNT_IF(<col> < 0) AS n_negative
FROM <catalog>.<schema>.<table> TABLESAMPLE (1 PERCENT);
```
Also: `DESCRIBE DETAIL <table>` (size, files, partitioning), `ANALYZE TABLE <table> COMPUTE STATISTICS FOR ALL COLUMNS` then `DESCRIBE EXTENDED <table> <col>`.

### Postgres / Redshift
```sql
SELECT
  MIN(<col>), MAX(<col>), AVG(<col>), STDDEV_SAMP(<col>),
  PERCENTILE_CONT(0.5)  WITHIN GROUP (ORDER BY <col>) AS p50,
  PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY <col>) AS p99,
  SUM(CASE WHEN <col> < 0 THEN 1 ELSE 0 END) AS n_negative
FROM <table>;
```
Postgres: `pg_stats` already holds `null_frac`, `n_distinct`, `most_common_vals` after `ANALYZE`.
Postgres sampling: `FROM <table> TABLESAMPLE SYSTEM (1)`. Redshift: `APPROXIMATE COUNT(DISTINCT <col>)`;
`PERCENTILE_CONT` is a leader-node-heavy op — use `APPROXIMATE PERCENTILE_DISC(0.5) WITHIN GROUP (ORDER BY <col>)`.

### SQL Server / Azure SQL / Fabric (T-SQL)
```sql
SELECT DISTINCT
  MIN(<col>) OVER () AS min_val, MAX(<col>) OVER () AS max_val,
  AVG(CAST(<col> AS FLOAT)) OVER () AS mean_val,
  PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY <col>) OVER () AS p50,
  PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY <col>) OVER () AS p99
FROM <schema>.<table>;
-- APPROX_COUNT_DISTINCT(<col>) and APPROX_PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY <col>) on SQL Server 2022+/Azure
```
Sampling: `FROM <table> TABLESAMPLE (1 PERCENT)`. Note `AVG` on INT truncates — cast to FLOAT.

### DuckDB (files or tables)
```sql
SUMMARIZE SELECT * FROM read_parquet('data/*.parquet');
-- per-column: min, max, approx_unique, avg, std, q25, q50, q75, count, null_percentage
SELECT * FROM read_csv_auto('file.csv') USING SAMPLE 10%;
```

## 4. Categorical top-N with share

```sql
SELECT <col>, COUNT(*) AS n,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM <table>
GROUP BY <col>
ORDER BY n DESC
LIMIT 20;
```

Variant detection (case/whitespace duplicates):

```sql
SELECT LOWER(TRIM(<col>)) AS normalized, COUNT(DISTINCT <col>) AS n_variants
FROM <table>
GROUP BY 1
HAVING COUNT(DISTINCT <col>) > 1;
```

## 5. Join coverage / orphans

```sql
SELECT
  COUNT(*)                                        AS child_rows,
  SUM(CASE WHEN p.<pk> IS NULL THEN 1 ELSE 0 END) AS orphans,
  ROUND(100.0 * SUM(CASE WHEN p.<pk> IS NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS orphan_pct
FROM <child> c
LEFT JOIN <parent> p ON c.<fk> = p.<pk>;
```

## 6. Missingness pattern over time

```sql
SELECT DATE_TRUNC('month', <date_col>) AS m,   -- BigQuery: DATE_TRUNC(<date_col>, MONTH); T-SQL: DATETRUNC(month, <date_col>)
       COUNT(*) AS n,
       AVG(CASE WHEN <col> IS NULL THEN 1.0 ELSE 0 END) AS null_rate
FROM <table>
GROUP BY 1
ORDER BY 1;
```
A null rate that jumps at a specific month usually means a schema or instrumentation change.

## Cost safety

* Snowflake: use an XS warehouse; `SAMPLE` / `LIMIT` in exploration; check query profile.
* BigQuery: dry-run (`bq query --dry_run`) and partition filters; `SELECT *` scans every column.
* Databricks: prefer a SQL warehouse; Delta `TABLESAMPLE`; avoid `collect()` of large frames.
