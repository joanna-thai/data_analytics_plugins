# Data cleaning recipes

SQL examples are Snowflake unless labelled; see the `sql-analysis` skill's
`references/dialects.md` for other engines.

## 1. Dates and timestamps

**Mixed formats in one column** — parse each known format, coalesce, report leftovers.

```sql
-- Snowflake
SELECT raw_date,
       COALESCE(TRY_TO_DATE(raw_date, 'YYYY-MM-DD'),
                TRY_TO_DATE(raw_date, 'DD/MM/YYYY'),
                TRY_TO_DATE(raw_date, 'DD-Mon-YYYY')) AS parsed_date
FROM src;
-- BigQuery: COALESCE(SAFE.PARSE_DATE('%Y-%m-%d', raw_date), SAFE.PARSE_DATE('%d/%m/%Y', raw_date))
-- Databricks: COALESCE(try_to_date(raw_date, 'yyyy-MM-dd'), try_to_date(raw_date, 'dd/MM/yyyy'))
-- T-SQL: COALESCE(TRY_CONVERT(date, raw_date, 23), TRY_CONVERT(date, raw_date, 103))
```

```python
import pandas as pd
s = df["raw_date"].astype("string").str.strip()
parsed = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
for fmt in ["%d/%m/%Y", "%d-%b-%Y"]:
    parsed = parsed.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))
unparsed = df.loc[parsed.isna() & s.notna(), "raw_date"]
print(f"{len(unparsed)} unparsed, e.g. {unparsed.unique()[:5].tolist()}")
```

```python
import polars as pl
df = df.with_columns(
    pl.coalesce(
        pl.col("raw_date").str.to_date("%Y-%m-%d", strict=False),
        pl.col("raw_date").str.to_date("%d/%m/%Y", strict=False),
    ).alias("parsed_date")
)
```

**Excel serial dates** (days since 1899-12-30): `pd.to_datetime(x, unit="D", origin="1899-12-30")`;
SQL: `DATEADD(day, x, '1899-12-30')`.

**Time zones**: naive local timestamps → localize with the *source* zone,
then convert to UTC; handle DST gaps/overlaps explicitly.

```python
ts = (pd.to_datetime(df["local_ts"])
        .dt.tz_localize("Europe/Berlin", ambiguous="NaT", nonexistent="shift_forward")
        .dt.tz_convert("UTC"))
```

## 2. Numbers from text

| Input | Rule |
|-------|------|
| `"$1,234.50"` | strip currency symbol and thousands separator |
| `"1.234,50"` (EU) | remove `.` then replace `,` with `.` — only for columns known to be EU format |
| `"(123.00)"` | accounting negative → `-123.00` |
| `"12%"` | → `0.12` (document whether stored as fraction or percent) |
| `"1.2K"`, `"3M"` | multiply by suffix |

```python
def parse_amount(s: pd.Series) -> pd.Series:
    t = s.astype("string").str.strip()
    neg = t.str.match(r"^\(.*\)$", na=False)
    t = t.str.replace(r"[^\d.\-]", "", regex=True)
    out = pd.to_numeric(t, errors="coerce")
    return out.where(~neg, -out)
```

## 3. Strings and categories

```python
import unicodedata
def norm(s: pd.Series) -> pd.Series:
    return (s.astype("string")
             .map(lambda x: unicodedata.normalize("NFKC", x) if isinstance(x, str) else x)
             .str.strip().str.replace(r"\s+", " ", regex=True).str.lower())

country_map = {"u.s.": "US", "usa": "US", "united states": "US", "uk": "GB", "united kingdom": "GB"}
df["country"] = norm(df["country"]).map(country_map).fillna(norm(df["country"]).str.upper())
```

Prefer a **mapping table** (seed/CSV checked into the repo) over long `CASE`
statements; report unmapped values.

```sql
SELECT s.*, COALESCE(m.canonical, 'UNMAPPED') AS country_code
FROM src s
LEFT JOIN ref_country_map m ON LOWER(TRIM(s.country)) = m.raw_value;
```

## 4. Deduplication with survivorship

```sql
-- keep the most complete, then most recent record per email
SELECT *
FROM customers
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY LOWER(TRIM(email))
  ORDER BY (IFF(phone IS NULL, 0, 1) + IFF(address IS NULL, 0, 1)) DESC,
           updated_at DESC, customer_id
) = 1;
```

Report: `n_rows`, `n_distinct_keys`, `n_duplicate_groups`, largest group size,
and 5 example groups for review.

## 5. Messy join keys

1. Normalize both sides identically (trim, case, strip punctuation, remove
   leading zeros only if semantically equal).
2. Exact join on the normalized key; measure match rate.
3. For the unmatched remainder, fuzzy candidates:

```python
# pip install rapidfuzz
from rapidfuzz import process, fuzz
choices = dim["name_norm"].tolist()
matches = [process.extractOne(n, choices, scorer=fuzz.token_sort_ratio, score_cutoff=90)
           for n in unmatched["name_norm"]]
```

DuckDB/Snowflake have `jaro_winkler_similarity` / `JAROWINKLER_SIMILARITY`;
Postgres has `pg_trgm` `similarity()`. Always review a sample; store
`match_method` and `match_score` columns.

## 6. Units and currency

```sql
-- FX: rate as of transaction date (latest rate on or before)
SELECT t.*, t.amount * r.rate_to_usd AS amount_usd, r.rate_date
FROM transactions t
ASOF JOIN fx_rates r
  MATCH_CONDITION (t.txn_date >= r.rate_date)      -- Snowflake ASOF JOIN
  ON t.currency = r.currency;
-- DuckDB: ASOF LEFT JOIN fx_rates r ON t.currency = r.currency AND t.txn_date >= r.rate_date
-- Elsewhere: join on currency + rate_date <= txn_date, then QUALIFY/ROW_NUMBER latest rate_date
```

```python
out = pd.merge_asof(tx.sort_values("txn_date"), fx.sort_values("rate_date"),
                    left_on="txn_date", right_on="rate_date", by="currency", direction="backward")
```

Units: convert to one canonical unit per measure in staging (kg, km, minutes,
minor currency units) and name columns with the unit (`weight_kg`).

## 7. Reshaping

| Shape change | SQL | pandas | polars |
|--------------|-----|--------|--------|
| Wide → long | `UNPIVOT (value FOR metric IN (q1, q2, q3))` | `df.melt(id_vars="id", var_name="metric")` | `df.unpivot(index="id", variable_name="metric")` |
| Long → wide | conditional aggregation / `PIVOT` | `df.pivot_table(index="id", columns="metric", values="value")` | `df.pivot(on="metric", index="id", values="value")` |
| Split "a;b;c" into rows | `LATERAL FLATTEN(SPLIT(x, ';'))` (SF) / `UNNEST(SPLIT(x, ';'))` (BQ) | `df.assign(x=df.x.str.split(";")).explode("x")` | `df.with_columns(pl.col("x").str.split(";")).explode("x")` |
| Split "Last, First" into columns | `SPLIT_PART(x, ',', 1)` | `df.x.str.split(",", n=1, expand=True)` | `pl.col("x").str.split_exact(",", 1).struct.unnest()` |

## 8. Excel / CSV exports from business systems

* Skip title rows (`header=n`), drop "Total" rows, forward-fill merged cells
  (`df[col].ffill()` for group labels), remove footnotes.
* Read every column as string first (`dtype=str`), then coerce deliberately.
* Watch for: thousands separators, trailing spaces, hidden sheets, formulas
  exported as values, Excel converting IDs to scientific notation (`1.23E+11`)
  — if that already happened, the digits are lost; get a new export as text.
* Encoding: try `utf-8-sig` (BOM) then `cp1252`/`latin-1`; never mix.

## Cleaning log

Record this alongside the output (markdown table, or a `cleaning_log` DataFrame
written next to the data):

| # | Step | Rule | Rows in | Rows out | Values changed | Notes |
|---|------|------|--------:|---------:|---------------:|-------|
| 1 | Drop test accounts | `email LIKE '%@example.com'` | 105,220 | 104,987 | – | 233 rows, per DATA_CONTEXT |
| 2 | Parse order_date | formats `%Y-%m-%d`, `%d/%m/%Y` | 104,987 | 104,987 | 3,412 | 12 unparsed → NULL, flagged |
| 3 | Dedupe on order_id | latest `updated_at` | 104,987 | 101,350 | – | 3,637 dupes from re-loads |

```python
log = []
def step(name, rule, before, after, changed=None, notes=""):
    log.append(dict(step=name, rule=rule, rows_in=len(before), rows_out=len(after),
                    values_changed=changed, notes=notes))
```
