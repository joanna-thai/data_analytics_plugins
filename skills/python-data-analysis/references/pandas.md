# pandas reference (2.x, forward-compatible with 3.0)

## Load efficiently

```python
import pandas as pd

orders = pd.read_csv(
    "data/raw/orders.csv",
    usecols=["order_id", "customer_id", "order_ts", "amount", "status"],
    dtype={"order_id": "string", "customer_id": "string", "status": "category"},
    parse_dates=["order_ts"],
    date_format="%Y-%m-%d %H:%M:%S",
    dtype_backend="pyarrow",          # pandas ≥ 2.0: nullable, compact, faster strings
)
orders["order_ts"] = orders["order_ts"].dt.tz_localize("UTC")
print(orders.shape, orders.memory_usage(deep=True).sum() / 1e6, "MB")

pd.read_parquet("data/raw/events.parquet", columns=["user_id", "event_ts"],
                filters=[("event_date", ">=", "2024-06-01")])  # pushdown with pyarrow
```

Excel: `pd.read_excel(path, sheet_name="Data", header=2, dtype=str)` then coerce.
Warehouse: `pd.read_sql(sql, engine)` (SQLAlchemy) or the connector's native
`fetch_pandas_all()` / `to_dataframe()` (see `warehouse-connections`).

## Method chaining style

```python
monthly = (
    orders
    .query("status != 'cancelled'")
    .assign(order_month=lambda d: d["order_ts"].dt.tz_convert("Europe/London")
                                               .dt.to_period("M").dt.to_timestamp())
    .groupby(["order_month", "customer_id"], as_index=False, observed=True)
    .agg(revenue=("amount", "sum"), orders=("order_id", "nunique"))
    .sort_values("order_month")
)
```

## Equivalence table

| Operation | pandas |
|-----------|--------|
| Filter | `df.loc[df["x"] > 0]` / `df.query("x > 0")` |
| New column | `df.assign(y=lambda d: d["x"] * 2)` |
| Conditional | `np.select([c1, c2], [v1, v2], default=v3)` / `np.where(c, a, b)` |
| Group + agg | `df.groupby("g", as_index=False).agg(n=("id", "nunique"), s=("x", "sum"))` |
| Window (per-group) | `df["rank"] = df.groupby("g")["x"].rank(method="first", ascending=False)` |
| Running total | `df.sort_values("t").groupby("g")["x"].cumsum()` |
| Lag | `df.sort_values("t").groupby("g")["x"].shift(1)` |
| Rolling 7d (time-based) | `df.set_index("t").groupby("g")["x"].rolling("7D").sum()` |
| Join | `a.merge(b, on="k", how="left", validate="many_to_one", indicator=True)` |
| Dedupe latest | `df.sort_values("updated_at").drop_duplicates("id", keep="last")` |
| Pivot | `df.pivot_table(index="r", columns="c", values="x", aggfunc="sum", fill_value=0)` |
| Unpivot | `df.melt(id_vars=["id"], var_name="metric", value_name="value")` |
| Explode list | `df.explode("items")` |
| Top-N per group | `df.sort_values("x", ascending=False).groupby("g").head(3)` |
| Date trunc | `df["t"].dt.to_period("M").dt.to_timestamp()` / `dt.floor("D")` |
| Binning | `pd.cut(df["age"], bins=[0, 18, 35, 65, 120], right=False)` |
| Null-safe count distinct | `df["id"].nunique(dropna=True)` |

## Pitfalls

* `merge` silently multiplies rows on duplicate keys — always `validate=`.
* `groupby` drops NULL keys by default (`dropna=True`).
* Integer columns with NaN become float (`1` → `1.0`) unless using `Int64` / pyarrow.
* `df.apply(axis=1)` is a Python loop — 100–1000× slower than vectorised ops.
* `inplace=True` doesn't save memory and is discouraged.
* `pd.to_datetime` without `format=` guesses per element (slow, ambiguous
  `01/02/2024`). Use `dayfirst=` only when you've verified the source format.
* `value_counts()` hides NULLs unless `dropna=False`.
* Float equality: use `np.isclose`; round money only at presentation.
* Mixed time zones: `pd.to_datetime(..., utc=True)` normalises.

## Memory

* `df.memory_usage(deep=True)`; convert repeated strings to `category`,
  downcast numerics `pd.to_numeric(s, downcast="integer")`, pyarrow strings.
* Process in chunks: `for chunk in pd.read_csv(path, chunksize=1_000_000): ...`
* If it doesn't fit: switch to DuckDB/polars lazy rather than chunk-juggling.
