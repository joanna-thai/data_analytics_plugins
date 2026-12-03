# Chart catalog

Data shape = what one row of the plotting table looks like *after* aggregation.
Support: ✅ native · ⚠️ possible with workaround/custom visual · ❌ not practical.

| Chart | Use when | Data shape | Python | Power BI | Excel | Tableau |
|-------|----------|-----------|--------|----------|-------|---------|
| Horizontal bar (sorted) | Compare ≤ 30 categories, long labels | category, value | ✅ | ✅ Bar | ✅ Bar | ✅ |
| Column | ≤ 12 time periods or short ordinal categories | period, value | ✅ | ✅ | ✅ | ✅ |
| Grouped bar | 2 dimensions, ≤ 3 groups each | cat, group, value | ✅ | ✅ Clustered | ✅ Clustered | ✅ |
| Stacked bar / column | Totals + rough composition | cat, part, value | ✅ | ✅ | ✅ | ✅ |
| 100% stacked | Composition share across categories | cat, part, value | ✅ | ✅ | ✅ | ✅ (percent of total) |
| Dot plot / lollipop | Many categories, value range far from 0 | cat, value | ✅ | ⚠️ (scatter) | ⚠️ (scatter) | ✅ |
| Dumbbell | Before/after per category | cat, v1, v2 | ✅ | ⚠️ (custom visual) | ⚠️ | ✅ (dual mark) |
| Slope chart | Change between 2 time points, ≤ 10 items | item, period, value | ✅ | ✅ (line, 2 points) | ✅ | ✅ |
| Line | Continuous trend, ≤ 6 highlighted series | date, series, value | ✅ | ✅ | ✅ | ✅ |
| Small multiples | Many series or segments, same scale | date, facet, value | ✅ (facets) | ✅ (small multiples) | ❌ (copy charts) | ✅ (rows/cols) |
| Area / stacked area | Volume over time; composition over time | date, part, value | ✅ | ✅ | ✅ | ✅ |
| Sparkline | KPI tiles, tables | date, value | ✅ | ✅ (table sparklines) | ✅ Sparklines | ✅ |
| Histogram | Distribution of one numeric variable | value (raw) | ✅ | ⚠️ (binning group) | ✅ (2016+) | ✅ (bins) |
| Box / violin | Compare distributions across groups | group, value (raw) | ✅ | ⚠️ (custom visual) | ✅ Box & Whisker | ✅ (box plot ref line) |
| ECDF | Compare full distributions precisely | group, value (raw) | ✅ | ❌ | ⚠️ | ⚠️ (table calc) |
| Scatter | Relationship of two numeric variables | x, y, [group, size] | ✅ | ✅ | ✅ | ✅ |
| Hexbin / 2D density | Scatter with > 5k points | x, y | ✅ | ❌ | ❌ | ⚠️ (density mark) |
| Heatmap | Matrix: cohort retention, correlation, hour×weekday | row, col, value | ✅ | ✅ (matrix + cond. format) | ✅ (cond. format) | ✅ (highlight table) |
| Waterfall | Bridge from A to B, contribution to change | step, delta | ✅ (plotly) | ✅ | ✅ (2016+) | ⚠️ (gantt trick) |
| Funnel | Sequential conversion steps | step, count | ✅ (plotly) | ✅ | ✅ (2019+) | ⚠️ |
| Sankey | Flows between states / sources | source, target, value | ✅ (plotly) | ⚠️ (custom visual) | ❌ | ⚠️ (extension) |
| Treemap | Hierarchical part-to-whole, many parts | path…, value | ✅ (plotly/squarify) | ✅ | ✅ | ✅ |
| Choropleth | Rates by region (normalised!) | region_code, rate | ✅ (plotly/geopandas) | ✅ (filled/shape map) | ✅ (map chart) | ✅ |
| Symbol / bubble map | Counts or totals by location | lat, lon, value | ✅ | ✅ (map / Azure map) | ⚠️ (3D maps) | ✅ |
| Bullet | KPI vs target with bands | kpi, actual, target | ✅ | ⚠️ (custom visual) | ⚠️ (bar combo) | ✅ (bullet graph) |
| KPI card | Single headline number + delta | value, prior | ✅ (plotly indicator) | ✅ Card/KPI | ✅ (cells) | ✅ (BAN) |
| Table / heat table | Exact lookup, many measures | rows × measures | ✅ (great_tables) | ✅ Table/Matrix | ✅ | ✅ |
| Pareto | 80/20 analysis | cat, value, cum_share | ✅ | ⚠️ (combo) | ✅ (histogram→Pareto) | ✅ (dual axis OK here) |
| Control chart | Process stability, anomalies vs limits | date, value, mean, UCL, LCL | ✅ | ⚠️ (lines) | ⚠️ (lines) | ✅ (ref bands) |

## Chart-specific rules

* **Pie/donut**: only for ≤ 3 parts of a meaningful whole; label percentages on the
  slices; never compare two pies.
* **Stacked bars**: only the bottom segment and the total are easy to compare —
  put the most important segment at the bottom (or use small multiples).
* **Heatmaps**: sequential palette for magnitude, diverging for ± around a
  midpoint (e.g. correlation centered at 0); annotate cells when ≤ ~100 cells.
* **Cohort retention**: rows = cohort (start month), columns = periods since
  start, values = % retained; mask incomplete cells instead of showing 0.
* **Waterfall**: start and end bars in neutral color, increases/decreases in two
  colorblind-safe colors (blue/orange, not green/red alone).
* **Maps**: choropleth only for normalised values (per capita, rate, share);
  raw counts mostly show population. Consider a sorted bar chart instead — it is
  often more precise.
* **Scatter**: add a trend line only when you state the fit method; jitter or
  alpha for overplotting; label outliers directly.
* **Pareto**: the one accepted dual axis (bars = value, line = cumulative %), both
  axes clearly labelled.
