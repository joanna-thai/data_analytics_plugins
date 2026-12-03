# Power Query (M) reference

## Query folding — keep it

Folding = Power Query translates steps into the source's native query (SQL).
Without it, Power BI downloads everything and transforms locally.

Order of steps for SQL sources:
1. `Source` → navigate to table (or use a **view** in the warehouse).
2. Filter rows (`Table.SelectRows`) and choose columns (`Table.SelectColumns`).
3. Rename, change types, simple merges/group-bys (these usually fold).
4. Non-folding steps last: `Table.AddIndexColumn`, `Table.Buffer`, custom
   functions per row, merges across different sources.

Check: right-click the step → **View Native Query** (greyed out = not folding),
or use *Query diagnostics*. For native SQL, `Value.NativeQuery(..., [EnableFolding=true])`
lets later steps keep folding.

```m
let
    Source = Snowflake.Databases(SnowflakeAccount, Warehouse),
    DB = Source{[Name = Database, Kind = "Database"]}[Data],
    Sch = DB{[Name = "MARTS", Kind = "Schema"]}[Data],
    Orders = Sch{[Name = "FCT_ORDERS", Kind = "Table"]}[Data],
    Filtered = Table.SelectRows(Orders, each [ORDER_DATE] >= #date(2023, 1, 1)),
    Kept = Table.SelectColumns(Filtered, {"ORDER_ID", "ORDER_DATE", "CUSTOMER_KEY", "AMOUNT"}),
    Typed = Table.TransformColumnTypes(Kept, {{"ORDER_DATE", type date}, {"AMOUNT", Currency.Type}})
in
    Typed
```

Connectors: `Sql.Database(server, db)`, `Snowflake.Databases(account, wh)`,
`GoogleBigQuery.Database()`, `Databricks.Catalogs(host, httpPath)`,
`PostgreSQL.Database(server, db)`, `AmazonRedshift.Database(server, db)`,
`Lakehouse.Contents()` / `Fabric.Warehouse()` in Fabric.

## Parameters (environment switching)

Create parameters (Manage Parameters → New): `Server`, `Database`, `Environment`.
Reference them in `Source` steps — deployment pipeline *parameter rules* rebind
them per stage. Never embed credentials in M; credentials live in the data
source settings / gateway.

```m
// Parameter definitions (as they appear in the advanced editor / TMDL expressions)
Server = "myaccount.snowflakecomputing.com" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
```

## Incremental refresh

1. Create **DateTime** parameters named exactly `RangeStart` and `RangeEnd`.
2. Filter the fact in a folding step:
   ```m
   Filtered = Table.SelectRows(Orders, each [ORDER_TS] >= RangeStart and [ORDER_TS] < RangeEnd)
   ```
   (`>=` start and `<` end — otherwise rows on boundaries are duplicated or lost.)
   For integer date keys: `each [DATE_KEY] >= Int32.From(DateTime.ToText(RangeStart, "yyyyMMdd"))`.
3. Table → *Incremental refresh*: archive e.g. 5 years, refresh last 10 days,
   optionally *Detect data changes* (max of an `updated_at` column) and *Get the
   latest data in real time with DirectQuery* (Premium/Fabric).
4. Publish; first refresh in the service builds partitions. Desktop only loads the
   parameter window — keep it small during development.

## Date table in M

```m
let
    StartDate = #date(2020, 1, 1),
    EndDate = Date.EndOfYear(DateTime.Date(DateTime.LocalNow())),
    FiscalYearStartMonth = 7,
    Dates = List.Dates(StartDate, Duration.Days(EndDate - StartDate) + 1, #duration(1, 0, 0, 0)),
    T = Table.FromList(Dates, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),
    Typed = Table.TransformColumnTypes(T, {{"Date", type date}}),
    AddCols = Table.AddColumn(Typed, "Year", each Date.Year([Date]), Int64.Type),
    M = Table.AddColumn(AddCols, "Month Number", each Date.Month([Date]), Int64.Type),
    MName = Table.AddColumn(M, "Month", each Date.ToText([Date], "MMM"), type text),
    YM = Table.AddColumn(MName, "Year Month", each Date.ToText([Date], "yyyy-MM"), type text),
    Q = Table.AddColumn(YM, "Quarter", each "Q" & Text.From(Date.QuarterOfYear([Date])), type text),
    WD = Table.AddColumn(Q, "Weekday Number", each Date.DayOfWeek([Date], Day.Monday) + 1, Int64.Type),
    WeekStart = Table.AddColumn(WD, "Week Start", each Date.StartOfWeek([Date], Day.Monday), type date),
    FY = Table.AddColumn(WeekStart, "Fiscal Year",
        each "FY" & Text.From(if Date.Month([Date]) >= FiscalYearStartMonth then Date.Year([Date]) + 1 else Date.Year([Date])), type text),
    Key = Table.AddColumn(FY, "DateKey", each Date.Year([Date]) * 10000 + Date.Month([Date]) * 100 + Date.Day([Date]), Int64.Type)
in
    Key
```
Then: *Mark as date table* on `Date`; sort `Month` by `Month Number`.

## Common transformations

```m
// Unpivot wide months into long format
Unpivoted = Table.UnpivotOtherColumns(Source, {"Product"}, "Month", "Value")

// Merge (left join) and expand
Merged = Table.NestedJoin(Orders, {"CUSTOMER_KEY"}, Customers, {"CUSTOMER_KEY"}, "C", JoinKind.LeftOuter),
Expanded = Table.ExpandTableColumn(Merged, "C", {"SEGMENT"})

// Group by
Grouped = Table.Group(Orders, {"CUSTOMER_KEY"}, {{"Orders", each Table.RowCount(_), Int64.Type},
                                                  {"Revenue", each List.Sum([AMOUNT]), type number}})

// Replace errors / nulls explicitly (don't silently drop)
Clean = Table.ReplaceValue(Source, null, 0, Replacer.ReplaceValue, {"QTY"})

// Remove duplicates on a key, keeping the latest (sort first, then Buffer to fix order)
Sorted = Table.Buffer(Table.Sort(Source, {{"UPDATED_AT", Order.Descending}})),
Deduped = Table.Distinct(Sorted, {"ORDER_ID"})
```

## Rules of thumb

* Do heavy transforms upstream (SQL/dbt); Power Query is for light shaping.
* Disable load for staging queries (right-click → *Enable load* off).
* Set data types explicitly once, near the end of folding steps.
* Avoid `Table.Buffer` unless needed for order-dependent logic; it blocks folding.
* Dataflows Gen2 / Fabric pipelines when multiple models reuse the same prep.
