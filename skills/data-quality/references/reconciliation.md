# Reconciliation between systems

Goal: prove two datasets (source vs. warehouse, old vs. new pipeline, dashboard
vs. finance) agree — or explain every difference.

## 0. Align definitions first

Before comparing numbers, write down for both sides: grain, filters (test
accounts? cancelled orders?), date basis (order vs. ship vs. recognition date),
time zone, currency & FX date, gross vs. net, as-of time (snapshot vs. live).
Most "mismatches" are definition mismatches.

## 1. Tiered comparison (cheap → expensive)

1. **Row counts** by day (or the natural partition).
2. **Control totals**: `SUM` of key measures, `COUNT(DISTINCT key)`, min/max dates, per partition.
3. **Drill into the partitions that differ**: per-key comparison.
4. **Row-level hash diff** for the remaining keys.

```sql
-- Steps 1–2: run on both sides with identical logic, then compare
SELECT CAST(order_date AS DATE) AS d,
       COUNT(*) AS n_rows,
       COUNT(DISTINCT order_id) AS n_orders,
       SUM(amount) AS amount
FROM <t>
WHERE order_date >= '2024-01-01'
GROUP BY 1;
```

## 2. Per-key diff (both sides in one warehouse)

```sql
SELECT COALESCE(a.id, b.id) AS id,
       CASE WHEN a.id IS NULL THEN 'missing_in_a'
            WHEN b.id IS NULL THEN 'missing_in_b'
            ELSE 'value_diff' END AS diff_type,
       a.amount AS amount_a, b.amount AS amount_b
FROM a FULL OUTER JOIN b ON a.id = b.id
WHERE a.id IS NULL OR b.id IS NULL
   OR ABS(COALESCE(a.amount, 0) - COALESCE(b.amount, 0)) > 0.005
   OR a.status IS DISTINCT FROM b.status;   -- NULL-safe; T-SQL < 2022: (a.status <> b.status OR (a.status IS NULL) <> (b.status IS NULL)) pattern
```

Summarise before listing: `SELECT diff_type, COUNT(*) ... GROUP BY 1`.

## 3. Row hash diff (many columns)

```sql
-- Snowflake:  HASH(col1, col2, ...)  or MD5(CONCAT_WS('|', ...))
-- BigQuery:   FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(col1, col2)))
-- Databricks: xxhash64(col1, col2, ...)  or sha2(concat_ws('|', ...), 256)
-- Postgres:   md5(ROW(col1, col2)::text)
-- T-SQL:      HASHBYTES('SHA2_256', CONCAT_WS('|', col1, col2))
SELECT id, MD5(CONCAT_WS('|', COALESCE(CAST(c1 AS VARCHAR), '∅'), COALESCE(CAST(c2 AS VARCHAR), '∅'))) AS h
FROM <t>;
```
Normalise first (trim, consistent decimals/timestamps precision, NULL token),
or every row will "differ".

Table-level fingerprint (Snowflake `HASH_AGG(*)`, BigQuery
`BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(t)))`) for a fast equal/not-equal answer.

## 4. Across systems (no shared engine)

* Extract control totals from each side to CSV/Parquet and compare in DuckDB or pandas:
```python
import pandas as pd
a = pd.read_csv("source_totals.csv"); b = pd.read_csv("dwh_totals.csv")
m = a.merge(b, on="d", how="outer", suffixes=("_src", "_dwh"), indicator=True)
m["diff"] = m["amount_dwh"] - m["amount_src"]
m["pct"] = m["diff"] / m["amount_src"].abs()
print(m[(m["_merge"] != "both") | (m["pct"].abs() > 0.001)])
```
* Tools: `datacompy` (pandas/Spark/Snowflake compare reports), `data-diff`-style hashing for large tables.

## 5. Tolerances

* Money: absolute ≤ 0.01 per row; aggregate relative ≤ 0.01% unless FX involved.
* Counts: exact, except for documented late-arriving data (state the cut-off time).
* Floating point: compare with tolerance, never `=`.

## 6. Report

| Check | Source | Warehouse | Diff | Diff % | Explained by |
|-------|-------:|----------:|-----:|-------:|-------------|
| Orders Jan | 48,210 | 48,195 | −15 | −0.03% | 15 test orders excluded in DWH (by design) |

Every unexplained difference gets an owner and a ticket.
