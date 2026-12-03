---
name: sql-performance
description: >-
  Diagnose and fix slow or expensive SQL on Snowflake, BigQuery, Databricks,
  Redshift, Postgres, SQL Server/Fabric and DuckDB: read EXPLAIN / query profiles,
  enable partition and cluster pruning, push predicates down, cut scanned bytes,
  fix join explosions, skew and spills, choose materialization, and control
  warehouse cost (warehouse sizing, BigQuery dry runs and bytes-billed limits,
  Databricks Photon, Z-order and liquid clustering). Use when a query is slow,
  times out, scans too much, costs too much, spills to disk, or the user asks to
  optimize, tune, speed up or reduce the cost of SQL or a dbt model.
---

# SQL performance

Make the query cheaper and faster **without changing its result**. Measure
before and after; never "optimize" by guessing.

## Project context first

Read `DATA_CONTEXT.md` for `warehouse`, partition/cluster columns listed under
*Known gotchas*, and any cost rules. If missing, ask which engine — tuning
advice is engine-specific. Check the table DDL / `information_schema` for
partitioning and clustering before proposing changes.

## Workflow

1. **Capture a baseline**: runtime, bytes/partitions scanned, rows produced,
   and cost. Get it from the engine (see [references/warehouse-tuning.md](references/warehouse-tuning.md)):
   Snowflake Query Profile / `QUERY_HISTORY`, BigQuery dry run + job
   statistics, Databricks Query Profile / Spark UI, `EXPLAIN (ANALYZE, BUFFERS)`
   in Postgres, `EXPLAIN` + `SVL_QUERY_SUMMARY` in Redshift, actual execution plan
   in SQL Server, `EXPLAIN ANALYZE` in DuckDB.
2. **Find the dominant operator** — the one step with most time/bytes. Typical
   culprits, in order of frequency:
   1. Full scans because the partition/cluster column isn't filtered (or is
      wrapped in a function: `WHERE DATE(ts) = …` defeats pruning on `ts`).
   2. Join explosion (many-to-many) — output rows ≫ input rows.
   3. Repeated scans of the same big table in multiple CTEs / subqueries.
   4. Large `ORDER BY` / `COUNT(DISTINCT)` / window over the whole table.
   5. Spilling to local/remote storage (memory too small for a sort/hash).
   6. Data skew: one join key (often NULL or a default like `-1`) has most rows.
3. **Apply the cheapest fix first** (rules below), one change at a time.
4. **Verify equality**: the optimized query returns the same result — compare
   row counts and a checksum (`SUM(HASH(*))` / `FARM_FINGERPRINT` /
   `md5(string_agg(...))`) or `EXCEPT` both ways on a sample window.
5. **Report**: before/after metrics, what changed, any trade-off (e.g. stale
   materialized data, approximate functions).

## Rules

* **Prune early:** filter partition/date columns with sargable predicates on the
  raw column (`ts >= '2024-06-01' AND ts < '2024-07-01'`), in the CTE that reads
  the table — not after joins.
* **Project early:** select only needed columns (columnar engines bill/scan by
  column). `SELECT *` on BigQuery pays for every column.
* **Aggregate before joining** large facts; join on the smallest possible sets.
* **Deduplicate once**, not inside every CTE; materialize reused heavy CTEs
  (temp table / dbt ephemeral → table) if the engine recomputes them.
* **Replace** `COUNT(DISTINCT)` on huge sets with `APPROX_COUNT_DISTINCT` / HLL
  when ±1–2% is acceptable — say so explicitly in the output.
* **Avoid** `ORDER BY` without `LIMIT` in intermediate steps, `UNION` where
  `UNION ALL` is correct, correlated subqueries that run per row, functions on
  join keys, and implicit type casts on join keys (`varchar = int`).
* **Skew:** filter or handle NULL/default keys separately; on Spark use AQE skew
  join hints or salting.
* **Physical design** (partitioning, clustering, sort keys, indexes,
  materialized views) is a change to shared infrastructure — propose it with
  expected benefit and cost; don't apply it without the user's approval.
* **Cost guardrails:** always `LIMIT`/sample during exploration; on BigQuery dry
  run first and set `maximum_bytes_billed`; on Snowflake use an appropriately
  sized warehouse with auto-suspend and a statement timeout.

## Techstack variants

| Engine | Pruning mechanism | First thing to check |
|--------|------------------|----------------------|
| Snowflake | micro-partitions + clustering keys, search optimization | Profile: "Partitions scanned vs total", spilling, "Exploding join" |
| BigQuery | partitioned + clustered tables, `require_partition_filter` | Dry-run bytes; slot ms; stage with max shuffle |
| Databricks | Delta data skipping, liquid clustering / Z-order, partitions | Query profile: files pruned, Photon usage, skew/spill in Spark UI |
| Redshift | sort keys (zone maps), dist keys | `EXPLAIN` for `DS_BCAST_INNER`/`DS_DIST_BOTH`, `SVL_QUERY_SUMMARY` disk-based steps |
| Postgres | B-tree/BRIN indexes, partitions | `EXPLAIN (ANALYZE, BUFFERS)` seq scans, row estimate errors |
| SQL Server / Fabric | indexes, columnstore, statistics | Actual plan: scans vs seeks, key lookups, spills, missing-index hints |
| DuckDB | row-group min/max, Hive partitioning in Parquet | `EXPLAIN ANALYZE`; read Parquet not CSV; `PRAGMA threads` |

## References

* [references/warehouse-tuning.md](references/warehouse-tuning.md) — per-engine
  commands to get plans/history, cost controls and physical design options.
* `sql-analysis` skill → `scripts/sql_check.py --partition table:col` flags
  missing partition filters and cartesian joins before you run anything.
