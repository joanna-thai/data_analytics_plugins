# polars reference (1.x)

Polars is expression-based and multi-threaded. Prefer the **lazy API**
(`scan_*` + `.collect()`) so the optimizer can push down filters/projections.

## Load

```python
import polars as pl

orders = (
    pl.scan_parquet("data/raw/orders/*.parquet")           # lazy, predicate pushdown
      .select("order_id", "customer_id", "order_ts", "amount", "status")
      .filter(pl.col("order_ts") >= pl.datetime(2024, 6, 1, time_zone="UTC"))
)
csv = pl.scan_csv("orders.csv", schema_overrides={"order_id": pl.String},
                  try_parse_dates=True)
df = orders.collect()            # materialise; .collect(engine="streaming") for > RAM
print(orders.explain())          # optimized plan
```

## Pipeline style

```python
monthly = (
    orders
    .filter(pl.col("status") != "cancelled")
    .with_columns(
        order_month=pl.col("order_ts").dt.convert_time_zone("Europe/London").dt.truncate("1mo")
    )
    .group_by("order_month", "customer_id")
    .agg(revenue=pl.col("amount").sum(), orders=pl.col("order_id").n_unique())
    .sort("order_month")
    .collect()
)
```

## Equivalence table

| Operation | polars |
|-----------|--------|
| Filter | `df.filter(pl.col("x") > 0)` |
| New column | `df.with_columns((pl.col("x") * 2).alias("y"))` |
| Conditional | `pl.when(c1).then(v1).when(c2).then(v2).otherwise(v3)` |
| Group + agg | `df.group_by("g").agg(pl.col("id").n_unique().alias("n"), pl.col("x").sum())` |
| Window (per-group) | `pl.col("x").rank("ordinal", descending=True).over("g")` |
| Running total | `pl.col("x").cum_sum().over("g", order_by="t")` |
| Lag | `pl.col("x").shift(1).over("g", order_by="t")` |
| Rolling 7d (time-based) | `df.sort("t").rolling("t", period="7d", group_by="g").agg(pl.col("x").sum())` |
| Join | `a.join(b, on="k", how="left", validate="m:1")` |
| As-of join | `a.join_asof(b, on="t", by="k", strategy="backward")` |
| Dedupe latest | `df.sort("updated_at").unique("id", keep="last", maintain_order=True)` |
| Pivot | `df.pivot(on="c", index="r", values="x", aggregate_function="sum")` |
| Unpivot | `df.unpivot(index="id", variable_name="metric", value_name="value")` |
| Explode list | `df.explode("items")` |
| Top-N per group | `df.sort("x", descending=True).group_by("g").head(3)` |
| Date trunc | `pl.col("t").dt.truncate("1mo")` |
| Binning | `pl.col("age").cut([18, 35, 65], left_closed=True)` |
| SQL | `pl.SQLContext(orders=df).execute("SELECT ...").collect()` / `df.sql("SELECT ... FROM self")` |

## pandas → polars gotchas

* No index. `reset_index()` habits disappear; sort explicitly.
* Strict typing: string `"1"` won't silently compare with int `1`; cast with `pl.col("x").cast(pl.Int64, strict=False)` (non-parsable → null).
* `null` vs `NaN` are different: `is_null()` vs `is_nan()`; `fill_null` vs `fill_nan`.
* Group order is not guaranteed — `maintain_order=True` or sort after.
* Names changed across versions (`groupby`→`group_by`, `melt`→`unpivot`,
  `with_row_count`→`with_row_index`). Check the installed version.
* Convert at boundaries only: `df.to_pandas()` / `pl.from_pandas(pdf)` (zero-copy with pyarrow).
