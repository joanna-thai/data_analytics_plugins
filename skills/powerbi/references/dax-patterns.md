# DAX patterns

Assumes a star schema with `Sales` (fact), `'Date'` (marked date table, one row
per day), `Product`, `Customer`, and base measures defined first. Replace names.

## Base measures (build everything on these)

```dax
Sales Amount = SUM ( Sales[Amount] )
Orders = DISTINCTCOUNT ( Sales[OrderID] )
Customers = DISTINCTCOUNT ( Sales[CustomerKey] )
Avg Order Value = DIVIDE ( [Sales Amount], [Orders] )
Gross Margin % = DIVIDE ( [Sales Amount] - [Total Cost], [Sales Amount] )
```

## Time intelligence (requires marked date table)

```dax
Sales YTD = TOTALYTD ( [Sales Amount], 'Date'[Date] )
Sales FYTD = TOTALYTD ( [Sales Amount], 'Date'[Date], "06-30" )   -- fiscal year ends 30 June

Sales PY = CALCULATE ( [Sales Amount], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
Sales YoY = [Sales Amount] - [Sales PY]
Sales YoY % = DIVIDE ( [Sales YoY], [Sales PY] )

Sales PM = CALCULATE ( [Sales Amount], DATEADD ( 'Date'[Date], -1, MONTH ) )
Sales MoM % = DIVIDE ( [Sales Amount] - [Sales PM], [Sales PM] )

Sales Rolling 3M =
CALCULATE (
    [Sales Amount],
    DATESINPERIOD ( 'Date'[Date], MAX ( 'Date'[Date] ), -3, MONTH )
)

Sales 7D Avg =
AVERAGEX (
    DATESINPERIOD ( 'Date'[Date], MAX ( 'Date'[Date] ), -7, DAY ),
    [Sales Amount]
)
```

Hide future/incomplete periods so YoY doesn't compare a partial current month:

```dax
Sales PY (to last data date) =
VAR LastSaleDate = CALCULATE ( MAX ( Sales[OrderDate] ), REMOVEFILTERS () )
VAR Result =
    CALCULATE (
        [Sales Amount],
        SAMEPERIODLASTYEAR ( 'Date'[Date] ),
        'Date'[Date] <= EDATE ( LastSaleDate, -12 )
    )
RETURN IF ( MIN ( 'Date'[Date] ) <= LastSaleDate, Result )
```

Using an inactive relationship (e.g. ship date):

```dax
Sales by Ship Date =
CALCULATE ( [Sales Amount], USERELATIONSHIP ( Sales[ShipDateKey], 'Date'[DateKey] ) )
```

## Running total

```dax
Sales Running Total =
CALCULATE (
    [Sales Amount],
    FILTER ( ALLSELECTED ( 'Date'[Date] ), 'Date'[Date] <= MAX ( 'Date'[Date] ) )
)
```
Use `ALL` instead of `ALLSELECTED` if the total should ignore the slicer's start date.

## Ratio to parent / % of total

```dax
% of Grand Total = DIVIDE ( [Sales Amount], CALCULATE ( [Sales Amount], ALL ( Product ) ) )
% of Visible Total = DIVIDE ( [Sales Amount], CALCULATE ( [Sales Amount], ALLSELECTED ( Product ) ) )

% of Parent Category =
VAR Parent = CALCULATE ( [Sales Amount], REMOVEFILTERS ( Product[Subcategory] ) )
RETURN
    SWITCH (
        TRUE (),
        ISINSCOPE ( Product[Subcategory] ), DIVIDE ( [Sales Amount], Parent ),
        ISINSCOPE ( Product[Category] ), DIVIDE ( [Sales Amount], CALCULATE ( [Sales Amount], REMOVEFILTERS ( Product[Category] ) ) ),
        1
    )
```

## Top-N with "Others"

```dax
-- Top N filter as a visual-level filter measure (=1)
Is Top N Product =
VAR N = SELECTEDVALUE ( 'Top N'[N], 10 )                 -- what-if parameter table
VAR Ranked = RANKX ( ALLSELECTED ( Product[ProductName] ), [Sales Amount], , DESC, DENSE )
RETURN IF ( Ranked <= N, 1, 0 )

Product Rank = RANKX ( ALLSELECTED ( Product[ProductName] ), [Sales Amount], , DESC, DENSE )
```

For a true "Others" row, add a disconnected table with product names + "Others":

```dax
Sales Top N + Others =
VAR N = SELECTEDVALUE ( 'Top N'[N], 10 )
VAR TopProducts = TOPN ( N, ALLSELECTED ( Product[ProductName] ), [Sales Amount] )
VAR CurrentName = SELECTEDVALUE ( 'Product Names Plus Others'[Name] )
RETURN
    IF (
        CurrentName = "Others",
        CALCULATE ( [Sales Amount], EXCEPT ( ALLSELECTED ( Product[ProductName] ), TopProducts ) ),
        IF (
            CurrentName IN SELECTCOLUMNS ( TopProducts, "n", Product[ProductName] ),
            CALCULATE ( [Sales Amount], TREATAS ( { CurrentName }, Product[ProductName] ) )
        )
    )
```

## Dynamic segmentation (customers by spend band)

```dax
-- 'Spend Bands' disconnected table: Band, Min, Max
Customers in Band =
COUNTROWS (
    FILTER (
        VALUES ( Customer[CustomerKey] ),
        VAR Spend = [Sales Amount]
        RETURN Spend >= MIN ( 'Spend Bands'[Min] ) && Spend < MAX ( 'Spend Bands'[Max] )
    )
)
```

## SELECTEDVALUE, dynamic titles, field-parameter-style switching

```dax
Selected Region = SELECTEDVALUE ( Geography[Region], "All regions" )
Report Title = "Net revenue — " & [Selected Region] & " — " & FORMAT ( MAX ( 'Date'[Date] ), "mmm yyyy" )

-- Measure switcher (prefer native Field Parameters where available)
Selected Metric =
SWITCH (
    SELECTEDVALUE ( 'Metric Picker'[Metric] ),
    "Revenue", [Sales Amount],
    "Orders", [Orders],
    "AOV", [Avg Order Value],
    BLANK ()
)
```

## New vs returning customers

```dax
New Customers =
VAR CurrentCustomers = VALUES ( Sales[CustomerKey] )
VAR MinDate = MIN ( 'Date'[Date] )
VAR PriorCustomers =
    CALCULATETABLE ( VALUES ( Sales[CustomerKey] ), 'Date'[Date] < MinDate, REMOVEFILTERS ( 'Date' ) )
RETURN COUNTROWS ( EXCEPT ( CurrentCustomers, PriorCustomers ) )

Returning Customers = [Customers] - [New Customers]
```

## Semi-additive measures (balances, inventory, headcount)

```dax
Closing Balance =
CALCULATE ( SUM ( Balances[Amount] ), LASTNONBLANK ( 'Date'[Date], CALCULATE ( COUNTROWS ( Balances ) ) ) )

Average Daily Balance = AVERAGEX ( VALUES ( 'Date'[Date] ), CALCULATE ( SUM ( Balances[Amount] ) ) )
```

## Many-to-many without a physical relationship

```dax
Budget (by Product Category) =
CALCULATE ( SUM ( Budget[Amount] ), TREATAS ( VALUES ( Product[Category] ), Budget[Category] ) )
```

## Currency conversion (daily rate)

Assumes `FxRates` (Date, FromCurrency, ToCurrency, Rate) is related to `'Date'`
and `'Currency'` is a disconnected slicer table.

```dax
Sales (Reporting Currency) =
VAR TargetCcy = SELECTEDVALUE ( 'Currency'[Code], "USD" )
RETURN
    SUMX (
        SUMMARIZE ( Sales, 'Date'[Date], Sales[CurrencyCode] ),
        VAR FromCcy = Sales[CurrencyCode]
        VAR Rate =
            IF (
                FromCcy = TargetCcy,
                1,
                CALCULATE (
                    MAX ( FxRates[Rate] ),
                    FxRates[ToCurrency] = TargetCcy,
                    FxRates[FromCurrency] = FromCcy
                )
            )
        RETURN CALCULATE ( SUM ( Sales[Amount] ) ) * Rate
    )
```

## Calculation group (time intelligence) — TMDL sketch

```tmdl
table 'Time Calc'
    calculationGroup
        calculationItem Current = SELECTEDMEASURE ()
        calculationItem YTD = CALCULATE ( SELECTEDMEASURE (), DATESYTD ( 'Date'[Date] ) )
        calculationItem PY = CALCULATE ( SELECTEDMEASURE (), SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
        calculationItem 'YoY %' =
            VAR Cur = SELECTEDMEASURE ()
            VAR Prev = CALCULATE ( SELECTEDMEASURE (), SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
            RETURN DIVIDE ( Cur - Prev, Prev )
            formatStringDefinition = "0.0%"
    column 'Time Calculation'
        dataType: string
        sourceColumn: Name
```

## Debugging checklist

1. Put the measure in a table visual with the dimension at the lowest grain.
2. In DAX Studio, `EVALUATE SUMMARIZECOLUMNS ( 'Date'[Month], "x", [Measure] )`.
3. Check which filters exist: temporary measure
   `Debug Filters = CONCATENATEX ( FILTERS ( Product[Category] ), Product[Category], ", " )`.
4. Compare to SQL at the same grain and filters.
