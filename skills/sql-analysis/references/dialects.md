# SQL dialect cheat sheet

Columns: **SF** Snowflake · **BQ** BigQuery · **DBX** Databricks / Spark SQL ·
**RS** Redshift · **PG** Postgres · **TSQL** SQL Server / Azure SQL / Fabric /
Synapse · **DDB** DuckDB. `d` = date, `ts` = timestamp. Watch argument order —
it differs between engines and is the most common porting bug.

When in doubt, transpile and then read the output:
`python3 ../scripts/sql_check.py q.sql --dialect snowflake --transpile bigquery`
(requires `pip install sqlglot`; always review — transpilation is not perfect).

## Dates and times

| Task | SF | BQ | DBX | RS | PG | TSQL | DDB |
|------|----|----|-----|----|----|------|-----|
| Truncate to month | `DATE_TRUNC('month', ts)` | `DATE_TRUNC(d, MONTH)` / `TIMESTAMP_TRUNC(ts, MONTH)` | `date_trunc('MONTH', ts)` / `trunc(d, 'MM')` | `DATE_TRUNC('month', ts)` | `date_trunc('month', ts)` | `DATETRUNC(month, d)` (2022+); else `DATEFROMPARTS(YEAR(d), MONTH(d), 1)` | `date_trunc('month', ts)` |
| Diff in days (b − a) | `DATEDIFF(day, a, b)` | `DATE_DIFF(b, a, DAY)` ⚠ end first | `datediff(b, a)` ⚠ end first; or `datediff(DAY, a, b)` | `DATEDIFF(day, a, b)` | `b::date - a::date` | `DATEDIFF(day, a, b)` | `date_diff('day', a, b)` |
| Diff in hours | `DATEDIFF(hour, a, b)` | `TIMESTAMP_DIFF(b, a, HOUR)` | `timestampdiff(HOUR, a, b)` | `DATEDIFF(hour, a, b)` | `EXTRACT(EPOCH FROM b - a)/3600` | `DATEDIFF(hour, a, b)` | `date_diff('hour', a, b)` |
| Add 7 days | `DATEADD(day, 7, d)` | `DATE_ADD(d, INTERVAL 7 DAY)` | `date_add(d, 7)` | `DATEADD(day, 7, d)` | `d + INTERVAL '7 days'` | `DATEADD(day, 7, d)` | `d + INTERVAL 7 DAY` |
| Convert UTC → local | `CONVERT_TIMEZONE('UTC','Europe/Paris', ts)` | `DATETIME(ts, 'Europe/Paris')` | `from_utc_timestamp(ts, 'Europe/Paris')` | `CONVERT_TIMEZONE('UTC','Europe/Paris', ts)` | `ts_tz AT TIME ZONE 'Europe/Paris'` | `ts AT TIME ZONE 'UTC' AT TIME ZONE 'W. Europe Standard Time'` (Windows zone names) | `ts_tz AT TIME ZONE 'Europe/Paris'` (ICU) |
| Local date of a UTC ts | `CONVERT_TIMEZONE('UTC','America/New_York', ts)::date` | `DATE(ts, 'America/New_York')` | `to_date(from_utc_timestamp(ts, 'America/New_York'))` | `CONVERT_TIMEZONE('UTC','America/New_York', ts)::date` | `(ts_tz AT TIME ZONE 'America/New_York')::date` | `CAST(ts AT TIME ZONE 'UTC' AT TIME ZONE 'Eastern Standard Time' AS date)` | `(ts_tz AT TIME ZONE 'America/New_York')::date` |
| ISO week start (Mon) | `DATE_TRUNC('week', d)` (depends on `WEEK_START` param) | `DATE_TRUNC(d, ISOWEEK)` | `date_trunc('WEEK', d)` (Monday) | `DATE_TRUNC('week', d)` (Monday) | `date_trunc('week', d)` (Monday) | `DATETRUNC(iso_week, d)` | `date_trunc('week', d)` (Monday) |
| Parse string → date | `TO_DATE(s, 'YYYY-MM-DD')` | `PARSE_DATE('%Y-%m-%d', s)` | `to_date(s, 'yyyy-MM-dd')` | `TO_DATE(s, 'YYYY-MM-DD')` | `to_date(s, 'YYYY-MM-DD')` | `CONVERT(date, s, 23)` / `TRY_CONVERT` | `strptime(s, '%Y-%m-%d')::date` |
| Epoch seconds → ts | `TO_TIMESTAMP(n)` | `TIMESTAMP_SECONDS(n)` | `timestamp_seconds(n)` | `TIMESTAMP 'epoch' + n * INTERVAL '1 second'` | `to_timestamp(n)` | `DATEADD(second, n, '1970-01-01')` | `to_timestamp(n)` |
| Now | `CURRENT_TIMESTAMP()` | `CURRENT_TIMESTAMP()` | `current_timestamp()` | `GETDATE()` / `SYSDATE` | `now()` | `SYSUTCDATETIME()` | `now()` |

## Strings, nulls, casting

| Task | SF | BQ | DBX | RS | PG | TSQL | DDB |
|------|----|----|-----|----|----|------|-----|
| String aggregate | `LISTAGG(x, ',') WITHIN GROUP (ORDER BY x)` | `STRING_AGG(x, ',' ORDER BY x)` | `array_join(array_sort(collect_list(x)), ',')` | `LISTAGG(x, ',') WITHIN GROUP (ORDER BY x)` | `string_agg(x, ',' ORDER BY x)` | `STRING_AGG(x, ',') WITHIN GROUP (ORDER BY x)` | `string_agg(x, ',' ORDER BY x)` |
| Safe cast | `TRY_CAST(s AS NUMBER)` (string input) / `TRY_TO_NUMBER` | `SAFE_CAST(x AS INT64)` | `try_cast(x AS INT)` | `CASE WHEN s ~ '^-?[0-9]+$' THEN s::int END` | `CASE WHEN pg_input_is_valid(s,'integer') THEN s::int END` (PG16+) | `TRY_CAST(x AS int)` | `TRY_CAST(x AS INTEGER)` |
| Null-safe equals | `EQUAL_NULL(a,b)` / `a IS NOT DISTINCT FROM b` | `a IS NOT DISTINCT FROM b` | `a <=> b` | `(a = b OR (a IS NULL AND b IS NULL))` | `a IS NOT DISTINCT FROM b` | `a IS NOT DISTINCT FROM b` (2022+) | `a IS NOT DISTINCT FROM b` |
| Inline if | `IFF(c, a, b)` | `IF(c, a, b)` | `if(c, a, b)` | `CASE` | `CASE` | `IIF(c, a, b)` | `if(c, a, b)` |
| Regex match | `REGEXP_LIKE(s, p)` | `REGEXP_CONTAINS(s, r'p')` | `s RLIKE 'p'` | `s ~ 'p'` | `s ~ 'p'` | `s LIKE` only (regex: `REGEXP_LIKE` 2025+ / CLR) | `regexp_matches(s, 'p')` |
| Case-insensitive like | `ILIKE` | `LOWER(s) LIKE` | `ILIKE` | `ILIKE` | `ILIKE` | depends on collation (`_CI_` default) | `ILIKE` |
| Identifier quoting | `"Col"` (unquoted → UPPER) | `` `col` `` | `` `col` `` | `"col"` (→ lower) | `"Col"` (unquoted → lower) | `[Col]` | `"Col"` |
| Integer `/` integer | decimal | FLOAT64 | double | **truncates** | **truncates** | **truncates** | double (`//` = int div) |

## Rows, windows, sets

| Task | SF | BQ | DBX | RS | PG | TSQL | DDB |
|------|----|----|-----|----|----|------|-----|
| `QUALIFY` | ✅ | ✅ (may need a `WHERE TRUE`) | ✅ | ✅ (2023+) | ❌ use CTE | ❌ use CTE | ✅ |
| Limit rows | `LIMIT n` | `LIMIT n` | `LIMIT n` | `LIMIT n` | `LIMIT n` | `TOP (n)` / `OFFSET 0 ROWS FETCH NEXT n ROWS ONLY` | `LIMIT n` |
| `GROUP BY ALL` | ✅ | ✅ | ✅ | ❌ (verify) | ❌ | ❌ | ✅ |
| Select all but col | `SELECT * EXCLUDE (c)` | `SELECT * EXCEPT (c)` | `SELECT * EXCEPT (c)` | ❌ | ❌ | ❌ | `SELECT * EXCLUDE (c)` |
| Sample ~1% | `SAMPLE (1)` | `TABLESAMPLE SYSTEM (1 PERCENT)` | `TABLESAMPLE (1 PERCENT)` | `WHERE RANDOM() < 0.01` | `TABLESAMPLE SYSTEM (1)` | `TABLESAMPLE (1 PERCENT)` | `USING SAMPLE 1%` |
| Approx distinct | `APPROX_COUNT_DISTINCT(x)` | `APPROX_COUNT_DISTINCT(x)` | `approx_count_distinct(x)` | `APPROXIMATE COUNT(DISTINCT x)` | ext. `hll` | `APPROX_COUNT_DISTINCT(x)` | `approx_count_distinct(x)` |
| Generate series | `TABLE(GENERATOR(ROWCOUNT=>n))` | `UNNEST(GENERATE_ARRAY(1,n))` | `explode(sequence(1,n))` | recursive CTE / numbers table | `generate_series(1,n)` | `GENERATE_SERIES(1,n)` (2022+) | `range(n)` / `generate_series` |

## Semi-structured data

| Task | SF | BQ | DBX | RS | PG | TSQL | DDB |
|------|----|----|-----|----|----|------|-----|
| JSON field as text | `col:a.b::string` | `JSON_VALUE(col, '$.a.b')` | `col:a.b` (string col) / `get_json_object(col,'$.a.b')` | `JSON_EXTRACT_PATH_TEXT(col,'a','b')` / SUPER `col.a.b` | `col->'a'->>'b'` | `JSON_VALUE(col, '$.a.b')` | `col->>'$.a.b'` |
| Parse JSON | `PARSE_JSON(s)` | `PARSE_JSON(s)` | `from_json(s, schema)` / `parse_json(s)` (VARIANT) | `JSON_PARSE(s)` (SUPER) | `s::jsonb` | `OPENJSON(s)` | `s::JSON` |
| Explode array | `, LATERAL FLATTEN(input => arr) f` → `f.value` | `CROSS JOIN UNNEST(arr) AS x` | `LATERAL VIEW explode(arr) t AS x` | `FROM t, t.arr AS x` (SUPER) | `CROSS JOIN LATERAL unnest(arr) AS x` | `CROSS APPLY OPENJSON(arr)` | `unnest(arr)` |
| Array length | `ARRAY_SIZE(a)` | `ARRAY_LENGTH(a)` | `size(a)` | `GET_ARRAY_LENGTH(a)` | `cardinality(a)` | `(SELECT COUNT(*) FROM OPENJSON(a))` | `len(a)` |

## Porting checklist

1. Argument order of `DATEDIFF`/`DATE_DIFF` and `DATEADD`/`DATE_ADD`.
2. Integer division and implicit casts (Postgres/Redshift/T-SQL truncate).
3. Identifier case folding (Snowflake UPPER vs Postgres lower) and quoting.
4. `QUALIFY`, `EXCLUDE/EXCEPT`, `GROUP BY ALL` availability.
5. Week start, time zone functions, timestamp types (`TIMESTAMP_NTZ/LTZ/TZ` in
   Snowflake; `TIMESTAMP` vs `DATETIME` in BigQuery; `timestamptz` in Postgres).
6. String comparison collation (T-SQL defaults to case-insensitive).
7. NULL ordering in `ORDER BY` (`NULLS FIRST/LAST` defaults differ).
8. Feature availability changes often — mark anything version-dependent and
   test on the target engine.
