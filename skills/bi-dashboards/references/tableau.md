# Tableau reference

## Data sources

* Prefer **published data sources** (certified) shared across workbooks; define
  calculations there once.
* **Live** for fresh, well-modelled warehouse tables with clustering on filter
  columns; **Extract** (.hyper) for speed, offline, or expensive sources. Use
  *incremental refresh* on a monotonically increasing column; aggregate extracts
  to visible dimensions; hide unused fields before extracting.
* Relationships (logical layer, "noodles") over physical joins: Tableau picks
  join type per viz and avoids duplication across different grains.
* Use **Custom SQL** sparingly — it blocks some optimisations; prefer views.

## Calculated fields

```tableau
// Ratio (aggregate first, then divide)
SUM([Profit]) / SUM([Sales])

// Safe division
IF SUM([Orders]) = 0 THEN NULL ELSE SUM([Sales]) / SUM([Orders]) END

// Date bucketing
DATETRUNC('month', [Order Date])
DATEDIFF('day', [Signup Date], [First Order Date])

// Period-to-date flags (parameter-driven)
[Order Date] >= DATETRUNC('year', [p_AsOfDate]) AND [Order Date] <= [p_AsOfDate]

// Prior-year same period
YEAR([Order Date]) = YEAR([p_AsOfDate]) - 1
AND [Order Date] <= DATEADD('year', -1, [p_AsOfDate])

// Bucketing
IF [Sales] >= 10000 THEN "Large" ELSEIF [Sales] >= 1000 THEN "Medium" ELSE "Small" END

// Dynamic measure via parameter
CASE [p_Metric]
  WHEN "Revenue" THEN SUM([Sales])
  WHEN "Orders"  THEN COUNTD([Order ID])
END
```

Mixing aggregate and row-level in one calc errors ("cannot mix aggregate and
non-aggregate") — wrap row-level parts in `ATTR()` or restructure.

## Level of Detail (LOD) expressions

Evaluated before (FIXED) or relative to (INCLUDE/EXCLUDE) the view's dimensions.

```tableau
// Customer-level first purchase date (cohort)
{ FIXED [Customer ID] : MIN([Order Date]) }

// Cohort month
DATETRUNC('month', { FIXED [Customer ID] : MIN([Order Date]) })

// Customer lifetime value, then average across customers in view
AVG({ FIXED [Customer ID] : SUM([Sales]) })

// Share of total ignoring the Region dimension in the view
SUM([Sales]) / SUM({ EXCLUDE [Region] : SUM([Sales]) })

// Average order value computed at order grain even when view is at month
AVG({ INCLUDE [Order ID] : SUM([Sales]) })

// Repeat customers
{ FIXED [Customer ID] : COUNTD([Order ID]) } > 1
```

Order of operations matters: extract/data-source filters → context filters →
**FIXED LOD** → dimension filters → INCLUDE/EXCLUDE → measure filters → table
calcs. To make a dimension filter affect a FIXED LOD, *Add to Context*.

## Table calculations

Computed on the aggregated result in the view; set *Compute Using* explicitly.

```tableau
RUNNING_SUM(SUM([Sales]))
SUM([Sales]) / TOTAL(SUM([Sales]))                      // percent of total
(ZN(SUM([Sales])) - LOOKUP(ZN(SUM([Sales])), -1)) / ABS(LOOKUP(ZN(SUM([Sales])), -1))   // growth vs previous
WINDOW_AVG(SUM([Sales]), -6, 0)                          // 7-period moving average
RANK_DENSE(SUM([Sales]))                                 // top-N with a filter on rank <= N
INDEX() <= [p_TopN]
```

Top-N with "Others": set (Top N by Sales) + calc `IF [Top N Set] THEN [Product] ELSE "Others" END`.

## Performance

* *Help → Settings and Performance → Start Performance Recording* — find slow
  queries vs slow rendering.
* Fewer marks (< ~10k per view), fewer quick filters (especially "Only relevant
  values"), prefer action filters and parameters.
* Use extracts with aggregation; materialise calcs in the extract.
* Avoid string calcs and `COUNTD` on very large live sources; precompute upstream.
* Dashboard size: fixed size renders faster than automatic.

## Design & publishing

* Containers (horizontal/vertical) for layout; consistent padding; dashboard
  actions (filter, highlight, go-to-sheet, parameter actions) for drill paths.
* Tooltips with viz-in-tooltip for detail; set *Show Missing Values* deliberately.
* Row-level security: user filters or `USERNAME()`/`ISMEMBEROF()` in a data source
  filter, or virtual connections with data policies.
* Version control: `.twb` is XML (diffable); `.twbx` is a zip. Tableau Server/Cloud
  REST API and `tabcmd` for automated publishing; Tableau Metadata API for lineage.
