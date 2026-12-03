# Excel formula cookbook (Microsoft 365)

Mark functions that need Microsoft 365 / Excel 2021+ when the audience may use
older versions (dynamic arrays, XLOOKUP, LET, LAMBDA, GROUPBY/PIVOTBY).

## Lookups

```excel
=XLOOKUP([@customer_id], tbl_customers[id], tbl_customers[segment], "Unknown", 0)
=XLOOKUP(1, (tbl_fx[ccy]=[@ccy])*(tbl_fx[date]=[@date]), tbl_fx[rate])          ' multi-key
=XLOOKUP(E2, tbl_tiers[min], tbl_tiers[tier], , -1)                              ' next smaller (banding)
=INDEX(tbl[revenue], MATCH(E2, tbl[region], 0))                                  ' legacy-compatible
```

## Conditional aggregation

```excel
=SUMIFS(tbl[revenue], tbl[region], $A2, tbl[date], ">="&$B$1, tbl[date], "<"&$C$1)
=COUNTIFS(tbl[status], "churned", tbl[month], E$1)
=AVERAGEIFS(tbl[aov], tbl[segment], "SMB")
=SUMPRODUCT((tbl[region]="West")*(tbl[qty])*(tbl[price]))                        ' weighted sums
```
Ratios: `=SUMIFS(num,…)/SUMIFS(den,…)` — never `AVERAGE` of row-level ratios.

## Dynamic arrays

```excel
=SORT(UNIQUE(tbl[region]))                                  ' distinct list that spills
=FILTER(tbl, (tbl[region]="West")*(tbl[revenue]>1000), "none")
=SORTBY(tbl[product], tbl[revenue], -1)
=TAKE(SORTBY(tbl[[product]:[revenue]], tbl[revenue], -1), 10)   ' top 10
=EDATE(DATE(2025,1,1), SEQUENCE(12,1,0))                    ' 12 month-start dates
=SUMIFS(tbl[revenue], tbl[region], A2#)                      ' A2# = whole spilled range
=GROUPBY(tbl[region], tbl[revenue], SUM)                     ' newest M365 builds
=PIVOTBY(tbl[region], tbl[month], tbl[revenue], SUM)
```

## LET and LAMBDA

```excel
=LET(rev, SUM(tbl[revenue]), cost, SUM(tbl[cost]), IF(rev=0, NA(), (rev-cost)/rev))

' Name Manager: GrowthPct = LAMBDA(cur, prev, IF(prev=0, NA(), cur/prev-1))
=GrowthPct(B3, B2)
' Name Manager: CAGR = LAMBDA(first, last, years, (last/first)^(1/years)-1)
```

## Dates

```excel
=EOMONTH([@date], 0)                       ' month end
=EOMONTH([@date], -1)+1                    ' month start
=TEXT([@date], "yyyy-mm")                  ' period label (text – for display only)
=WEEKDAY([@date], 2)                       ' Monday=1
=NETWORKDAYS(start, end, holidays)
=YEAR(EDATE([@date], 6))                   ' fiscal year when FY starts in July
=DATEDIF(start, end, "m")                  ' whole months between dates
```

## Growth, shares, variance

```excel
=IF(prev=0, NA(), cur/prev - 1)            ' growth %
=[@revenue] / SUM(tbl[revenue])            ' share of total
=actual - budget                           ' variance (abs)
=IF(budget=0, NA(), actual/budget - 1)     ' variance %
=RANK.EQ([@revenue], tbl[revenue], 0)      ' rank
=PERCENTRANK.INC(tbl[revenue], [@revenue])
```

## Statistics

```excel
=MEDIAN(tbl[x])   =PERCENTILE.INC(tbl[x], 0.9)   =STDEV.S(tbl[x])
=CORREL(tbl[x], tbl[y])   =SLOPE(tbl[y], tbl[x])   =FORECAST.LINEAR(x, known_y, known_x)
=FORECAST.ETS(target_date, values, timeline, 1)    ' exponential smoothing with seasonality
=CONFIDENCE.T(0.05, STDEV.S(tbl[x]), COUNT(tbl[x]))
=T.TEST(range1, range2, 2, 3)                      ' two-tailed Welch t-test p-value
```

## Finance

```excel
=NPV(rate, cashflows_from_year1) + cf0
=IRR(cashflows)     =XIRR(cashflows, dates)     =PMT(rate/12, n_months, -principal)
```

## PivotTables (manual, in Excel)

* Source = an Excel Table so new rows are included on refresh.
* Values → *Show Values As* → % of Grand Total / % of Parent / Difference From.
* Group dates by Months/Quarters/Years; add Slicers and a Timeline.
* `GETPIVOTDATA` references are stable when the layout changes.
* Data Model + DAX measures (Power Pivot) for multi-table pivots and distinct counts.

## Power Query in Excel

* Data → Get Data → From Database/File/Folder; transform; *Close & Load To…*
  (Table, PivotTable report, or *Only Create Connection* + Data Model).
* *From Folder* combines monthly files with identical structure.
* Parameters via a named cell: `Excel.CurrentWorkbook(){[Name="p_StartDate"]}[Content]{0}[Column1]`.
* *Refresh All* (Ctrl+Alt+F5); set *Refresh data when opening the file* for recurring reports.
* Same M language as Power BI — see the `powerbi` skill's `power-query-m.md`.
