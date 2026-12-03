---
name: python-data-analysis
description: >-
  Idiomatic, reproducible Python for data analysis with pandas, polars, DuckDB
  and PySpark: project layout, notebooks vs scripts, method chaining, dtypes and
  memory, joins/groupby/window equivalents, reading CSV/Parquet/Excel/warehouse
  data, avoiding SettingWithCopy and silent row loss, and testing analyses with
  assertions and pytest. Use when the user writes or reviews pandas, polars,
  duckdb or pyspark code, builds a notebook, asks to load, transform, merge,
  aggregate or reshape a DataFrame, hits memory/performance problems, or wants
  to convert code between pandas, polars, SQL and Spark.
---

# Python data analysis

Produce analysis code that is correct, re-runnable top-to-bottom, and fast
enough — in the DataFrame library the project already uses.

## Project context first

Read `DATA_CONTEXT.md` for `python_stack` (pandas / polars / pyspark), notebook
platform, and warehouse. Match the existing stack and versions (check
`requirements.txt` / `pyproject.toml`); don't introduce polars into a pandas
project (or vice versa) without being asked. If the context file is missing,
infer from imports and suggest `/da-setup`.

## Workflow

1. **Pick the engine by data size and location**
   | Situation | Use |
   |-----------|-----|
   | Data lives in a warehouse | Push the heavy lifting to SQL; pull the aggregated result |
   | Local files < ~1 GB | pandas (or polars if the project uses it) |
   | Local files 1–100 GB, single machine | DuckDB or polars lazy (`scan_parquet`) |
   | Already on Spark / Databricks, or > memory of one machine | PySpark |
2. **Load explicitly**: declare `dtype`/schema, parse dates, pick columns
   (`usecols` / `columns=`), and record row counts right after loading.
3. **Transform in a pipeline** (method chaining / lazy query) with named
   intermediate steps; one function per logical step if it's reused.
4. **Assert invariants** after every join/filter: row counts, key uniqueness,
   no unexpected nulls (see Rules). Fail loudly instead of printing.
5. **Aggregate and validate** against a known total (warehouse query, finance figure).
6. **Persist outputs** to Parquet/CSV with a deterministic name in `outputs/`
   or `data/processed/`, never overwrite raw inputs.

## Rules

* **Joins:** use `validate=` in pandas (`"one_to_one"`, `"many_to_one"`) and
  `indicator=True` to count unmatched rows; in polars use `validate="m:1"`.
  Check `len(before) == len(after)` for left joins onto dimensions.
* **No chained assignment** (`df[df.a > 0]["b"] = 1`). Use `.loc[mask, "b"] = 1`
  or `df.assign(...)`. With pandas ≥ 2.2 consider `pd.options.mode.copy_on_write = True`
  (default in pandas 3.0).
* **Dtypes:** IDs as strings (leading zeros!), money as `Decimal`/integers in
  minor units or float64 with explicit rounding at the end, categories for
  low-cardinality strings, nullable ints (`Int64`) or pyarrow types where NULLs exist.
* **Dates:** parse with explicit `format=`; store UTC (`tz_localize("UTC")`)
  and convert to the reporting zone once (`tz_convert`). Never compare naive vs aware.
* **No loops over rows** (`iterrows`, `apply(axis=1)`) for arithmetic — vectorise
  or use `np.select`, `pl.when()`, or SQL. `apply` is acceptable for complex
  per-row Python logic on small data only.
* **groupby:** `dropna=False` when NULL groups matter; use named aggregations
  `agg(revenue=("amount", "sum"))`; `observed=True` for categoricals.
* **Reproducibility:** pinned dependencies, `random_state`/seed everywhere,
  relative paths from project root (`pathlib`), no hidden notebook state —
  "Restart & Run All" must succeed before sharing.
* **Secrets:** read credentials from env vars (`os.environ[...]`) or a secret
  manager — never in notebooks or committed `.py` files.
* **Large outputs in notebooks:** display `head()`, `describe()`, shapes — never
  print full DataFrames with customer data.

## Notebook hygiene

* Top cell: purpose, author, date, data sources, parameters (papermill-style).
* Imports and config once at the top; functions in `src/` once reused twice.
* Clear outputs containing sensitive data before committing; consider
  `nbstripout` or `jupytext` (pair `.ipynb` with `.py`) for clean diffs.
* End with a "Findings" markdown cell that states the answer, not just charts.

## Recommended layout

```
project/
├── data/{raw,interim,processed}/   # raw is read-only; gitignored
├── notebooks/  01_explore.ipynb, 02_model.ipynb
├── src/<pkg>/  io.py, transform.py, metrics.py
├── tests/      test_transform.py   # pytest on small fixtures
├── outputs/    figures/, tables/
├── DATA_CONTEXT.md
└── pyproject.toml / requirements.txt (pinned)
```

## Testing analyses

```python
def test_revenue_by_month_matches_total(orders_fixture):
    out = revenue_by_month(orders_fixture)
    assert out["revenue"].sum() == pytest.approx(orders_fixture["amount"].sum())
    assert out["month"].is_unique
```
Use tiny hand-made fixtures that include edge cases: NULLs, duplicates, time
zone boundaries, zero denominators. For data validation at scale see the
`data-quality` skill (pandera / Great Expectations).

## Techstack variants

| Library | Reference |
|---------|-----------|
| pandas (2.x/3.x) | [references/pandas.md](references/pandas.md) |
| polars (eager + lazy) | [references/polars.md](references/polars.md) |
| DuckDB (SQL on files/DataFrames) | [references/duckdb.md](references/duckdb.md) |
| PySpark / Databricks | [references/pyspark.md](references/pyspark.md) |

Each reference has the same operation-equivalence table so code can be ported
between libraries line by line.

## References

* [references/pandas.md](references/pandas.md) — idioms, dtypes, memory, pitfalls.
* [references/polars.md](references/polars.md) — expressions, lazy API, pandas → polars.
* [references/duckdb.md](references/duckdb.md) — querying files and DataFrames with SQL.
* [references/pyspark.md](references/pyspark.md) — Spark DataFrame idioms and performance.
