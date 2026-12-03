# DuckDB reference (1.x)

In-process analytical SQL over local/remote files and in-memory DataFrames.
Excellent for 1–100 GB on a laptop, for prototyping warehouse SQL, and for
joining CSV/Parquet/Excel without a server.

## Basics

```python
import duckdb

con = duckdb.connect("analysis.duckdb")       # or duckdb.connect() for in-memory
con.sql("SET memory_limit = '8GB'")

# Query files directly (globs, hive partitions, remote via httpfs/S3)
con.sql("""
    SELECT customer_id, date_trunc('month', order_ts) AS month, SUM(amount) AS revenue
    FROM read_parquet('data/raw/orders/*.parquet', hive_partitioning = true)
    WHERE order_ts >= TIMESTAMP '2024-06-01'
    GROUP BY ALL
    ORDER BY month
""").df()                                     # → pandas; .pl() → polars; .arrow()

# Query a pandas/polars DataFrame in scope by its variable name
import pandas as pd
orders_df = pd.read_csv("orders.csv")
duckdb.sql("SELECT status, COUNT(*) FROM orders_df GROUP BY ALL").show()

# Parameterised queries (never f-string user input)
con.execute("SELECT * FROM read_csv_auto(?) WHERE amount > ?", ["orders.csv", 100]).df()
```

Excel: `INSTALL excel; LOAD excel; SELECT * FROM read_xlsx('file.xlsx', sheet = 'Data');`
(DuckDB ≥ 1.2; older: `spatial` extension `st_read`).
Postgres/MySQL/SQLite attach: `ATTACH 'dbname=x host=...' AS pg (TYPE postgres, READ_ONLY);`.
CLI: `duckdb analysis.duckdb -c "SELECT ..."`; `.mode markdown` for pasteable tables.

## Equivalence table

| Operation | DuckDB SQL |
|-----------|-----------|
| Filter | `WHERE x > 0` |
| New column | `SELECT *, x * 2 AS y` / `SELECT * REPLACE (x * 2 AS x)` |
| Conditional | `CASE WHEN ... END` / `if(c, a, b)` |
| Group + agg | `SELECT g, count(DISTINCT id), sum(x) FROM t GROUP BY ALL` |
| Window | `rank() OVER (PARTITION BY g ORDER BY x DESC)` |
| Running total | `sum(x) OVER (PARTITION BY g ORDER BY t ROWS UNBOUNDED PRECEDING)` |
| Lag | `lag(x) OVER (PARTITION BY g ORDER BY t)` |
| Join / as-of | `LEFT JOIN b USING (k)` / `ASOF LEFT JOIN rates r ON t.k = r.k AND t.ts >= r.ts` |
| Dedupe latest | `QUALIFY row_number() OVER (PARTITION BY id ORDER BY updated_at DESC) = 1` |
| Pivot / unpivot | `PIVOT t ON c USING sum(x) GROUP BY r` / `UNPIVOT t ON COLUMNS(* EXCLUDE id) INTO NAME metric VALUE value` |
| Explode | `SELECT unnest(items) FROM t` |
| Date trunc | `date_trunc('month', t)` |
| Describe/profile | `SUMMARIZE SELECT * FROM t` / `DESCRIBE t` |
| Write Parquet | `COPY (SELECT ...) TO 'out.parquet' (FORMAT parquet, PARTITION_BY (year))` |

## Tips

* `SUMMARIZE` gives min/max/approx unique/null %/quartiles per column — great first EDA step.
* `SELECT * EXCLUDE (col)`, `COLUMNS('regex')`, `GROUP BY ALL`, `ORDER BY ALL` reduce boilerplate.
* DuckDB SQL is close to Postgres; use it to prototype logic, then translate
  to the warehouse dialect (`sql-analysis` → `scripts/sql_check.py --transpile`).
* MotherDuck: `duckdb.connect("md:my_db")` with `MOTHERDUCK_TOKEN` env var.
