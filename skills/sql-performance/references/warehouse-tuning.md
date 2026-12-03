# Warehouse tuning reference

Per engine: **how to see what happened**, **cost guardrails**, **physical design
levers**. Physical design changes alter shared tables — propose, don't apply.

---

## Snowflake

**Observe**
```sql
-- recent queries for this user (INFORMATION_SCHEMA: last 7 days, no latency)
SELECT query_id, total_elapsed_time/1000 AS s, warehouse_size,
       bytes_scanned, partitions_scanned, partitions_total,
       bytes_spilled_to_local_storage, bytes_spilled_to_remote_storage, query_tag
FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER(RESULT_LIMIT => 50))
ORDER BY start_time DESC;

-- operator-level stats for one query (what the Query Profile shows)
SELECT * FROM TABLE(GET_QUERY_OPERATOR_STATS('<query_id>'));

EXPLAIN USING TEXT SELECT ...;    -- compile-time plan, partitions to scan
```
Account-wide history: `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` (up to ~45 min latency,
1 year retention).

**Read the profile:** `partitions_scanned / partitions_total` near 1 → no pruning.
Any remote spill → warehouse too small for that sort/join *or* the join explodes.
"Exploding join" / output rows ≫ input → fix the join, not the warehouse.

**Cost guardrails**
```sql
ALTER SESSION SET QUERY_TAG = 'analysis:churn_q3';        -- attribute cost
ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 600;
USE WAREHOUSE ANALYST_XS;                                  -- start small
```
Warehouses: `AUTO_SUSPEND = 60`, resource monitors with credit quotas. Scale **up**
(size) for one big spilling query; scale **out** (multi-cluster) for concurrency.
Result cache returns identical queries free for 24 h if data unchanged.

**Physical design**
* Clustering key on large (multi-TB) tables filtered by a column:
  `ALTER TABLE t CLUSTER BY (event_date);` — check
  `SELECT SYSTEM$CLUSTERING_INFORMATION('t', '(event_date)');` first.
* Search optimization for selective point lookups: `ALTER TABLE t ADD SEARCH OPTIMIZATION ON EQUALITY(col);`
* Materialized views (single table), dynamic tables for incremental pipelines.
* Query Acceleration Service for outlier scan-heavy queries.

---

## BigQuery

**Observe**
```bash
bq query --use_legacy_sql=false --dry_run 'SELECT ...'          # bytes that would be processed
bq query --use_legacy_sql=false --maximum_bytes_billed=10000000000 'SELECT ...'
```
```python
from google.cloud import bigquery
client = bigquery.Client()
job = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
print(f"{job.total_bytes_processed / 1e9:.2f} GB")
```
```sql
SELECT job_id, total_bytes_billed/1e9 AS gb_billed, total_slot_ms/1000 AS slot_s,
       TIMESTAMP_DIFF(end_time, start_time, SECOND) AS s, query
FROM `region-us`.INFORMATION_SCHEMA.JOBS_BY_USER
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
ORDER BY total_bytes_billed DESC LIMIT 20;
```
Execution graph in the console: look for the stage with the largest
shuffle/"Compute" time and skew (max ≫ avg).

**Gotchas:** `LIMIT` does **not** reduce bytes billed on non-clustered tables.
`SELECT *` bills every column. Wildcard tables need `_TABLE_SUFFIX` filters.
Filter partitions with constant expressions (`DATE(ts) >= '2024-06-01'` on a
`DATE(ts)`-partitioned table is fine; a subquery-derived value may not prune).

**Physical design**
```sql
CREATE TABLE ds.events_p
PARTITION BY DATE(event_ts)
CLUSTER BY user_id, event_name
OPTIONS (require_partition_filter = TRUE)
AS SELECT * FROM ds.events;
```
Materialized views, BI Engine reservations, search indexes for needle lookups.
On-demand vs capacity (slots) pricing changes what "expensive" means — check.

---

## Databricks (SQL warehouses / Spark)

**Observe**
```sql
EXPLAIN FORMATTED SELECT ...;     -- physical plan; look for BroadcastHashJoin vs SortMergeJoin
DESCRIBE DETAIL catalog.schema.t; -- numFiles, sizeInBytes, clusteringColumns
SELECT statement_id, total_duration_ms, read_bytes, read_files, pruned_files, statement_text
FROM system.query.history
WHERE executed_by = current_user() ORDER BY start_time DESC LIMIT 20;
```
Query Profile (SQL warehouses) or Spark UI: files pruned, spill, skewed tasks
(max task time ≫ median), Photon coverage.

**Levers**
* Liquid clustering (preferred for new tables): `ALTER TABLE t CLUSTER BY (event_date, user_id); OPTIMIZE t;`
  or `CLUSTER BY AUTO` with predictive optimization.
* Legacy: `OPTIMIZE t ZORDER BY (user_id)`; partition only by low-cardinality
  columns with ≥ 1 GB per partition.
* Small files → `OPTIMIZE`; stats → `ANALYZE TABLE t COMPUTE STATISTICS FOR ALL COLUMNS`.
* Joins: broadcast small dims `SELECT /*+ BROADCAST(d) */ ...`; AQE (on by
  default) handles skew joins and coalesces partitions.
* Photon-enabled warehouses for SQL; serverless for bursty workloads; set
  `SET STATEMENT_TIMEOUT = 1800;` on SQL warehouses.
* Disk cache benefits repeated reads — warm vs cold runs differ; compare like for like.

---

## Redshift

```sql
EXPLAIN SELECT ...;   -- look for DS_BCAST_INNER / DS_DIST_BOTH (data redistribution)
SELECT query, step, label, is_diskbased, workmem FROM svl_query_summary
WHERE query = <id> ORDER BY step;       -- is_diskbased = 't' → spill
SELECT * FROM stl_alert_event_log WHERE query = <id>;   -- missing stats, nested loops
SELECT query_id, elapsed_time, query_text FROM sys_query_history ORDER BY start_time DESC LIMIT 20;
SET statement_timeout TO 600000;        -- ms
```
Levers: `DISTKEY` on the common large-join key (or `DISTSTYLE ALL` for small
dims, `AUTO` by default), `SORTKEY` on the filter/date column, `ANALYZE`,
`VACUUM`, materialized views with auto refresh, WLM query monitoring rules,
Serverless usage limits (RPU-hours).

---

## Postgres

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) SELECT ...;  -- ⚠ ANALYZE executes the query
SET statement_timeout = '60s';
SELECT query, calls, mean_exec_time, rows FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 20;
```
Read: estimated vs actual rows (≫10× off → `ANALYZE table` / extended
statistics), Seq Scan on big tables with selective filters, Sort/Hash with
"external merge Disk" (raise `work_mem` for the session).
Levers: B-tree (incl. partial and covering `INCLUDE`) indexes, BRIN on
append-only timestamp columns, declarative partitioning, materialized views,
read replicas for analytics.

---

## SQL Server / Azure SQL / Fabric Warehouse / Synapse

```sql
SET STATISTICS IO, TIME ON;   -- logical reads per table
-- Include Actual Execution Plan (SSMS / Azure Data Studio): scans vs seeks, key lookups,
-- spills (warning icons), estimated vs actual rows, missing-index hints.
SELECT TOP 20 qs.total_elapsed_time/qs.execution_count AS avg_us, st.text
FROM sys.dm_exec_query_stats qs CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
ORDER BY avg_us DESC;
```
Levers: clustered columnstore for large fact tables, nonclustered indexes for
lookups, `UPDATE STATISTICS`, Query Store for regressions/parameter sniffing.
Fabric Warehouse: `queryinsights.exec_requests_history` and
`queryinsights.long_running_queries`; statistics are mostly automatic.
Synapse dedicated pools: distribution (`HASH`/`ROUND_ROBIN`/`REPLICATE`) like Redshift.

---

## DuckDB

```sql
EXPLAIN ANALYZE SELECT ...;
SET memory_limit = '8GB'; SET threads = 8; SET temp_directory = '/tmp/duck_spill';
```
Levers: query Parquet (not CSV) — convert once with
`COPY (SELECT * FROM read_csv('x.csv')) TO 'x.parquet' (FORMAT parquet);`;
Hive-partitioned layouts (`PARTITION_BY (year, month)`) + `hive_partitioning = true`;
select only needed columns; sort data by common filter columns for row-group
pruning; persistent `.duckdb` file for repeated work.

---

## Proving the optimized query is equivalent

```sql
-- any engine with EXCEPT (BigQuery: EXCEPT DISTINCT; T-SQL: EXCEPT)
(SELECT * FROM old_q EXCEPT SELECT * FROM new_q)
UNION ALL
(SELECT * FROM new_q EXCEPT SELECT * FROM old_q);   -- expect 0 rows
```
`EXCEPT` is set-based (ignores duplicate counts) — also compare `COUNT(*)` and
sums of key measures.
