---
name: data-visualization
description: >-
  Choose the right chart and design it so the insight is obvious, then route the
  build to the project's tool (Python matplotlib/seaborn/plotly/altair, Power BI,
  Excel, Tableau, Looker, Streamlit). Covers chart selection by question type
  (comparison, trend, distribution, composition, relationship, geo, flow), design
  rules (insight titles, sorted bars, zero baselines, direct labels, color for
  meaning, colorblind-safe palettes, small multiples instead of dual axes) and
  accessibility. Use when the user asks to plot, chart, graph, visualize, "make a
  figure", pick a chart type, improve or critique a chart, build visuals for a
  report or deck, or style charts consistently.
---

# Data visualization

Turn a question + dataset into a chart whose title states the answer and whose
design makes that answer visible in under five seconds.

## Project context first

Read `DATA_CONTEXT.md` (created by the `data-project-context` skill / `/da-setup`):

* `bi_tool` decides **where** the chart is built (see Router below).
* `viz_libs` decides the Python library (default: matplotlib + seaborn for static,
  plotly for interactive).
* `Conventions → Chart style` holds brand colors/fonts — use them instead of defaults.
* `Sensitive data` — never plot row-level PII; aggregate first.

If the file is missing, infer from the repo and suggest `/da-setup`.

## Workflow

1. **Write the question and the one-sentence answer** you expect the chart to show
   ("Did churn rise after the price change?" → "Churn rose from 2.1% to 3.4% in
   the 6 weeks after the March price change").
2. **Pick the chart** from the decision table below. If two fit, choose the one
   that needs less explanation.
3. **Shape the data first** (aggregate in SQL/pandas): one row per mark, tidy/long
   format, explicit sort order, units converted (k, M, %).
4. **Build in the target tool** (Router). For Python use the house style:
   ```python
   import sys; sys.path.insert(0, "<this-skill-dir>/scripts")
   from chart_style import apply_house_style, PALETTE, format_axis, save_chart
   apply_house_style()
   ```
5. **Apply the design rules** (below) — title = insight, label directly, remove
   chart junk, highlight what matters in color, everything else grey.
6. **Self-review** with the checklist at the end; fix before showing.
7. **Deliver** with a 1–2 sentence caption: what it shows, data source, date range,
   any filter or caveat.

## Choosing the chart

| Question type | Default chart | Alternatives | Avoid |
|---------------|---------------|--------------|-------|
| Compare categories | Horizontal bar, sorted | Dot plot, lollipop | Pie with > 3 slices, 3D |
| Compare across two groupings | Grouped bar (≤ 3 groups) | Small multiples, heatmap | Stacked bars for comparing inner segments |
| Trend over time | Line | Area (single series), column (≤ 12 periods) | Line for unordered categories |
| Trend for many series | Small multiples of lines | Highlight one line, grey the rest | Spaghetti chart with legend of 10+ |
| Change between two points | Slope chart, dumbbell | Bar of deltas | Two pies |
| Distribution (one variable) | Histogram | Box/violin, ECDF, density | Mean-only bar |
| Compare distributions | Box/violin, ridgeline | Overlaid ECDF | Bars of means without spread |
| Part-to-whole (static) | Stacked 100% bar, single bar | Treemap, pie ≤ 3 parts | Donut with 8 slices |
| Part-to-whole (over time) | Stacked area / stacked column | 100% stacked area | Multiple pies |
| Relationship (2 numeric) | Scatter (+ trend line) | Hexbin / 2D density for > 5k points | Line chart |
| Relationship (many vars) | Correlation heatmap, pair plot | Parallel coordinates | 3D scatter |
| Ranking | Sorted bar, bump chart (over time) | Table with bars | Unsorted bars |
| Deviation / variance | Diverging bar around target/zero | Waterfall (bridges) | Two-axis line |
| Contribution to change | Waterfall | Sorted diverging bar | Stacked bar |
| Geo | Choropleth (rates, normalised!) | Symbol map (counts) | Choropleth of raw counts |
| Flow / funnel | Funnel bar, Sankey | Step bar with % conversion | Pie |
| Single KPI | Big number + delta + sparkline | Bullet chart vs target | Gauge |
| Exact lookup | Table (with conditional formatting) | Heat table | Chart for 3 numbers |

Full catalog with data shapes and tool support: [references/chart-catalog.md](references/chart-catalog.md).

## Design rules

* **Title states the insight**, subtitle states the metric, unit, filter and period:
  "Mobile drives 80% of the Q3 revenue decline" / "Revenue, USD, Jul–Sep 2025 vs 2024".
* **Sort** categorical bars by value (unless the category is ordinal: age band, month).
* **Bars start at zero.** Lines may zoom in, but say so if the range is narrow.
* **Label directly** (end of line, end of bar) instead of legends when ≤ 6 series.
* **Minimal ink**: no 3D, no shadows, light or no gridlines (y only), no box border,
  no redundant axis title when units are in the subtitle.
* **Color has meaning**: one highlight color for the story, grey (#B0B0B0) for
  context; diverging palette only for data with a meaningful midpoint; sequential
  for ordered magnitude. Keep the same color for the same entity across charts.
* **Colorblind-safe**: use the Okabe–Ito palette (`PALETTE` in `chart_style.py`);
  never encode meaning in red vs green alone — add labels, markers or position.
* **No dual axes.** Use small multiples sharing the x-axis, or index both series
  (base = 100). Dual axes let the scaling choice invent correlations.
* **Small multiples** over crowded single charts: shared axes, same scale, ≤ 12 panels.
* **Numbers readable**: thousands separators, `k`/`M` suffixes, % with sensible
  decimals (`format_axis`). Round to the precision the decision needs.
* **Annotate events** (launches, outages, price changes) directly on time series.
* **Aspect ratio**: time series wider than tall (~16:9); rankings taller as needed.
* **Truthful**: show uncertainty (CIs, error bars, bands) when comparing estimates;
  normalise per-capita/per-user for geo and group comparisons.

## Accessibility

* Contrast ≥ 4.5:1 for text; minimum 9 pt in exported figures (≈ 12 px on screen).
* Don't rely on color alone — combine with labels, shapes, line styles.
* Provide alt text: "<chart type> of <metric> by <dimension>, <period>. Key
  takeaway: <insight>." Put it in the caption, notebook markdown or BI alt-text field.
* Interactive charts: keyboard-accessible filters, tooltips that repeat the value
  and unit, and a downloadable table behind each visual.

## Router — build in the project's tool

| `bi_tool` in DATA_CONTEXT | Build with | Skill |
|---------------------------|-----------|-------|
| `powerbi` | Power BI visuals + DAX measures (never pre-aggregate what a measure should compute) | `powerbi` |
| `excel` | Native Excel charts via xlsxwriter/openpyxl (editable, not images) | `excel-reporting` |
| `tableau`, `looker`, `looker-studio`, `metabase`, `superset`, `streamlit`, `dash` | That tool's native charts; Streamlit/Dash use plotly | `bi-dashboards` |
| `notebooks` or none | matplotlib/seaborn (static), plotly/altair (interactive) | this skill → [references/python-charts.md](references/python-charts.md) |
| Slides / docs | Static PNG + SVG via `save_chart`, 200 dpi, house style | this skill + `analysis-reporting` |

When the request does not specify, prefer the project's `bi_tool` for recurring
reporting and Python for one-off analysis.

## Pitfalls

* Plotting unaggregated millions of points — aggregate or use hexbin/datashader.
* Averages of averages / ratios of sums vs sums of ratios — compute the metric
  correctly *before* plotting (see `metrics-and-kpis`).
* Incomplete last period (partial month) shown as a drop — trim or mark it.
* Time zones and fiscal calendars not matching `DATA_CONTEXT.md`.
* Categorical colors that change between charts in the same report.
* Log scales without saying so in the axis label.

## Self-review checklist

- [ ] Title is the takeaway; subtitle has metric, unit, period, filter.
- [ ] Chart type matches the question (table above).
- [ ] Sorted; bars at zero; no dual axis; no 3D.
- [ ] Highlight color used for the story only; palette colorblind-safe.
- [ ] Axis numbers formatted; units present once.
- [ ] Source + date + caveats in caption; alt text written.
- [ ] Partial periods and outliers handled and explained.

## References

* [references/chart-catalog.md](references/chart-catalog.md) — every chart type with
  data shape, when to use, and support in Python / Power BI / Excel / Tableau.
* [references/python-charts.md](references/python-charts.md) — copy-paste
  matplotlib, seaborn, plotly and altair recipes in the shared house style.
* [scripts/chart_style.py](scripts/chart_style.py) — `apply_house_style()`,
  `PALETTE`, `format_axis()`, `highlight_colors()`, `save_chart()`; run
  `python3 scripts/chart_style.py --demo out/` to render sample charts.
