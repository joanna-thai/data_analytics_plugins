---
name: data-cleaning
description: >-
  Clean and wrangle messy data in SQL, pandas or polars: type coercion, parsing
  dates and time zones, deduplication, missing-value strategy, outlier handling,
  string and category normalization, fuzzy/messy join keys, unit and currency
  conversion, and reshaping (pivot, unpivot, explode, split). Every step is
  logged and reversible so row counts reconcile. Use when the user says data is
  messy, dirty, inconsistent or duplicated, asks to clean, standardize,
  normalize, dedupe, impute, fix types or dates, parse Excel/CSV exports, or
  prepare a dataset for analysis or modelling.
---

# Data cleaning

Turn raw data into an analysis-ready table **without silently losing or
inventing information** — every row dropped or value changed is counted and
explained.

## Project context first

Read `DATA_CONTEXT.md` for `python_stack` / `sql_dialect`, the reporting time
zone, currency, and *Known gotchas* (known duplicates, test accounts, sentinel
values). Do the cleaning where the data lives: SQL/dbt staging models for
warehouse tables, pandas/polars for files. If the context file is missing,
suggest `/da-setup`.

## Workflow

1. **Profile first** (`exploratory-data-analysis` skill or `SUMMARIZE` in
   DuckDB): types, null %, distinct counts, min/max, top values, sample of
   "weird" rows. Write down every issue before fixing any.
2. **Keep raw immutable.** Clean into a new table/DataFrame/file; keep the
   source key so any cleaned row can be traced back.
3. **Fix in this order** (later steps depend on earlier ones):
   1. Structure: header rows, merged cells, wide-vs-long, split columns.
   2. Types: IDs → string, numbers (strip `$`, `,`, `%`, spaces; handle
      `(123)` negatives), booleans, dates/timestamps with explicit formats + time zone.
   3. Sentinels → NULL: `''`, `'N/A'`, `'null'`, `-1`, `9999-12-31`, `1900-01-01`, `0` where 0 is impossible.
   4. Normalize strings/categories: trim, case, unicode (NFKC), collapse
      whitespace, map synonyms (`"U.S."`, `"USA"`, `"United States"` → `US`).
   5. Deduplicate: exact duplicates, then key duplicates with an explicit
      survivorship rule (latest `updated_at`, most complete row, source priority).
   6. Validate ranges & cross-field rules (`end >= start`, `age 0–120`, `qty * price ≈ amount`).
   7. Missing values: decide per column (below).
   8. Outliers: flag first, decide with the user (below).
   9. Standardize units/currencies to the project's reporting unit.
4. **Log a cleaning report**: for each step, rows in → rows out, values
   changed, and the rule. Use the [cleaning log template](references/recipes.md#cleaning-log).
5. **Validate** the output: primary key unique, totals reconcile to source
   (± explained differences), no unexpected NULLs → hand over to the
   `data-quality` skill for automated checks.

## Rules

* Never drop rows silently. `dropna()` / `WHERE x IS NOT NULL` must be
  accompanied by a count and a reason.
* Never impute the target variable or IDs. Never impute in a way that leaks
  future information (fit imputers on the training split only).
* Prefer **flags over deletion** for outliers and suspect rows
  (`is_outlier`, `is_suspect_duplicate`) so analysts can include/exclude.
* Parse dates with an explicit format; if formats are mixed, parse each
  pattern separately and report unparsed rows. Never let `01/02/2024` be guessed.
* Store timestamps in UTC; derive local dates once with the project time zone.
* Currency conversion uses the rate **as of the transaction date** (as-of join
  to an FX table), and records the rate source.
* Keep leading zeros (postcodes, account numbers, SKUs) by reading as strings.
* Fuzzy matching produces *candidates* with a score — require a threshold and
  manual review of a sample before treating matches as truth.

## Missing values — decision table

| Situation | Strategy |
|-----------|----------|
| Missing means zero (no orders that day) | Fill 0 — after confirming with the source owner |
| Missing completely at random, < ~5 % rows, not the analysis focus | Drop rows (log count) |
| Categorical | Explicit `"Unknown"` category |
| Numeric feature for modelling | Median/mode or model-based imputation **fit on train**; add `was_missing` indicator |
| Time series gaps | Forward-fill only for state variables (price, status); interpolate only for smooth physical measures; never for counts |
| Missing not at random (e.g. income withheld) | Don't impute blindly — analyse missingness as a signal and report it |

## Outliers — decision table

| Cause | Action |
|-------|--------|
| Data error (negative age, 1e9 price, unit mix-up) | Fix if the rule is clear (÷100 for cents), else set NULL + flag |
| Legit extreme (whale customer, Black Friday) | Keep; report with and without; use medians/robust stats |
| Test / internal / fraud / bot traffic | Exclude via documented filter, per `DATA_CONTEXT.md` |
| Unknown | Flag (IQR × 3 or robust z > 3.5 using MAD), show examples, ask |

## Techstack variants

| Task | SQL | pandas | polars |
|------|-----|--------|--------|
| Safe numeric parse | `TRY_CAST(REGEXP_REPLACE(x, '[^0-9.-]', '') AS DECIMAL(18,2))` | `pd.to_numeric(s.str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")` | `pl.col("x").str.replace_all(r"[^0-9.\-]", "").cast(pl.Float64, strict=False)` |
| Trim + lower | `LOWER(TRIM(x))` | `s.str.strip().str.lower()` | `pl.col("x").str.strip_chars().str.to_lowercase()` |
| Sentinel → NULL | `NULLIF(NULLIF(TRIM(x), ''), 'N/A')` | `s.replace({"": pd.NA, "N/A": pd.NA})` | `pl.when(pl.col("x").is_in(["", "N/A"])).then(None).otherwise(pl.col("x"))` |
| Dedupe latest | `QUALIFY ROW_NUMBER() OVER (PARTITION BY id ORDER BY updated_at DESC) = 1` | `df.sort_values("updated_at").drop_duplicates("id", keep="last")` | `df.sort("updated_at").unique("id", keep="last")` |

Full recipes (dates, time zones, fuzzy keys, FX conversion, Excel exports,
reshaping) in [references/recipes.md](references/recipes.md).

## References

* [references/recipes.md](references/recipes.md) — side-by-side SQL / pandas /
  polars recipes and the cleaning-log template.
* `exploratory-data-analysis` skill — profiling before cleaning.
* `data-quality` skill — turning cleaning rules into automated tests.
* `data-privacy-governance` skill — masking/hashing PII during cleaning.
