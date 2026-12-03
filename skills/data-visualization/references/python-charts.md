# Python chart recipes (house style)

Every recipe assumes tidy data in a pandas DataFrame `df` and the house style:

```python
import sys
sys.path.insert(0, "<data-visualization-skill-dir>/scripts")
import matplotlib.pyplot as plt
from chart_style import (apply_house_style, PALETTE, CONTEXT_GREY, format_axis,
                         highlight_colors, add_titles, add_source, save_chart, human_number)
apply_house_style()
```

Library choice: **matplotlib/seaborn** for static report/slide figures;
**plotly** for interactive HTML, notebooks shared with stakeholders, Streamlit/Dash;
**altair** for declarative, faceted exploratory charts (Vega-Lite, good defaults).

---

## Matplotlib / seaborn

### Sorted horizontal bar with highlight and direct labels
```python
d = df.groupby("channel", as_index=False)["revenue"].sum().sort_values("revenue")
fig, ax = plt.subplots(figsize=(8, 0.4 * len(d) + 1.5))
ax.barh(d["channel"], d["revenue"], color=highlight_colors(d["channel"], "Mobile"))
ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True)
format_axis(ax, axis="x", kind="thousands", currency="$")
for y, v in enumerate(d["revenue"]):
    ax.text(v, y, f"  ${human_number(v)}", va="center")
add_titles(ax, "Mobile revenue is a fifth of desktop", "Revenue, USD, Q3 2025")
add_source(fig, "Source: finance.fct_orders · net of refunds")
save_chart(fig, "reports/figures/revenue_by_channel")
```

### Line chart with direct labels and event annotation
```python
d = df.pivot_table(index="month", columns="plan", values="churn_rate")
fig, ax = plt.subplots()
for i, col in enumerate(d.columns):
    color = PALETTE[0] if col == "Pro" else CONTEXT_GREY
    ax.plot(d.index, d[col], color=color)
    ax.annotate(col, (d.index[-1], d[col].iloc[-1]), xytext=(6, 0),
                textcoords="offset points", va="center", color=color)
ax.axvline(pd.Timestamp("2025-03-01"), color="#666", ls="--", lw=1)
ax.text(pd.Timestamp("2025-03-01"), ax.get_ylim()[1], " price change", va="top", color="#666")
format_axis(ax, kind="percent", decimals=1)
add_titles(ax, "Pro churn jumped after the March price change", "Monthly churn rate by plan")
```

### Small multiples (instead of spaghetti or dual axes)
```python
import seaborn as sns
g = sns.relplot(data=df, x="week", y="orders", col="region", col_wrap=3,
                kind="line", height=2.4, aspect=1.4, color=PALETTE[0],
                facet_kws={"sharey": True})
g.set_titles("{col_name}"); g.set_axis_labels("", "Orders")
g.figure.suptitle("West is the only region still declining", x=0.01, ha="left", y=1.03,
                  fontweight="bold")
```

### Distribution: histogram + box comparison
```python
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
ax1.hist(df["order_value"], bins="fd", color=PALETTE[0])           # Freedman–Diaconis bins
ax1.axvline(df["order_value"].median(), color="#333", ls="--")
sns.boxplot(data=df, x="segment", y="order_value", ax=ax2, color=PALETTE[5],
            showfliers=False, order=df.groupby("segment")["order_value"].median().sort_values().index)
```
Skewed data: use `ax.set_xscale("log")` and say "log scale" in the label, or ECDF:
`sns.ecdfplot(data=df, x="order_value", hue="segment", palette=PALETTE)`.

### Scatter with trend line and overplotting control
```python
fig, ax = plt.subplots()
ax.scatter(df["sessions"], df["revenue"], s=12, alpha=0.3, color=PALETTE[0], linewidths=0)
import numpy as np
m, b = np.polyfit(df["sessions"], df["revenue"], 1)
xs = np.linspace(df["sessions"].min(), df["sessions"].max(), 50)
ax.plot(xs, m * xs + b, color=PALETTE[3], lw=1.5, label=f"OLS fit, slope={m:.2f}")
```
More than ~5k points: `ax.hexbin(x, y, gridsize=40, cmap="Blues", mincnt=1)`.

### Heatmap (cohort retention / correlation)
```python
ret = cohorts.pivot(index="cohort_month", columns="months_since", values="retention")
fig, ax = plt.subplots(figsize=(10, 6))
sns.heatmap(ret, annot=True, fmt=".0%", cmap="Blues", cbar=False, ax=ax,
            mask=ret.isna(), linewidths=0.5, linecolor="white")
# correlation: sns.heatmap(corr, cmap="RdBu", center=0, vmin=-1, vmax=1, annot=True, fmt=".2f")
```

### Waterfall (bridge) in matplotlib
```python
steps = pd.Series({"Q2 revenue": 1200, "Price": 80, "Volume": -150, "Mix": 35, "FX": -20})
start, deltas = steps.iloc[0], steps.iloc[1:]
bottoms = start + deltas.cumsum().shift(fill_value=0)
bottoms = bottoms.where(deltas >= 0, bottoms + deltas)
fig, ax = plt.subplots()
ax.bar(["Q2 revenue"], [start], color=CONTEXT_GREY)
ax.bar(deltas.index, deltas.abs(), bottom=bottoms,
       color=[PALETTE[0] if v >= 0 else PALETTE[1] for v in deltas])
end = start + deltas.sum()
ax.bar(["Q3 revenue"], [end], color=CONTEXT_GREY)
```

---

## Plotly (interactive)

House template once per session:
```python
import plotly.graph_objects as go, plotly.io as pio, plotly.express as px
pio.templates["house"] = go.layout.Template(layout=dict(
    font=dict(family="Inter, Arial, sans-serif", size=13, color="#333"),
    colorway=PALETTE, plot_bgcolor="white", paper_bgcolor="white",
    xaxis=dict(showgrid=False, linecolor="#888"),
    yaxis=dict(gridcolor="#E5E5E5", zeroline=False),
    title=dict(x=0.01, xanchor="left"), margin=dict(l=60, r=30, t=80, b=50),
    hoverlabel=dict(bgcolor="white")))
pio.templates.default = "simple_white+house"
```

```python
# Line with insight title + subtitle
fig = px.line(df, x="date", y="active_users", color="plan",
              title="Pro adoption doubled after launch<br><sup>Daily active users by plan</sup>")
fig.update_yaxes(tickformat="~s", title=None)            # 1.2k, 3M
fig.update_traces(hovertemplate="%{x|%b %d}: %{y:,.0f}")
fig.add_vline(x="2025-03-01", line_dash="dash", annotation_text="launch")
fig.write_html("reports/figures/dau.html", include_plotlyjs="cdn")
fig.write_image("reports/figures/dau.png", scale=2)     # needs `pip install kaleido`
```

```python
# Funnel, waterfall, sankey, treemap, choropleth
px.funnel(steps_df, x="users", y="step")
go.Figure(go.Waterfall(x=labels, y=deltas, measure=["absolute", *["relative"] * (len(labels) - 2), "total"],
                       increasing=dict(marker_color=PALETTE[0]), decreasing=dict(marker_color=PALETTE[1]),
                       totals=dict(marker_color=CONTEXT_GREY)))
go.Figure(go.Sankey(node=dict(label=nodes), link=dict(source=src_idx, target=tgt_idx, value=vals)))
px.treemap(df, path=["region", "country"], values="revenue")
px.choropleth(df, locations="iso3", color="revenue_per_capita", color_continuous_scale="Blues")
# KPI card
go.Figure(go.Indicator(mode="number+delta", value=1.23e6, delta=dict(reference=1.1e6, relative=True)))
```

Percent axes: `tickformat=".0%"` (fractions). Currency: `tickprefix="$"`. Facets:
`facet_col="region", facet_col_wrap=3`, then `fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))`.

---

## Altair (declarative)

```python
import altair as alt
alt.themes.register("house", lambda: {"config": {
    "range": {"category": PALETTE},
    "title": {"anchor": "start", "fontSize": 15},
    "axis": {"grid": False, "domainColor": "#888"},
    "axisY": {"grid": True, "gridColor": "#E5E5E5"},
    "view": {"stroke": None}}})
alt.themes.enable("house")

bars = alt.Chart(df).mark_bar().encode(
    x=alt.X("revenue:Q", axis=alt.Axis(format="~s", title=None)),
    y=alt.Y("channel:N", sort="-x", title=None),
    color=alt.condition(alt.datum.channel == "Mobile", alt.value(PALETTE[0]), alt.value(CONTEXT_GREY)),
    tooltip=["channel", alt.Tooltip("revenue:Q", format=",.0f")],
).properties(title={"text": "Mobile lags other channels", "subtitle": "Revenue, USD, Q3 2025"})
labels = bars.mark_text(align="left", dx=4).encode(text=alt.Text("revenue:Q", format="~s"))
(bars + labels).save("revenue.html")   # .save("x.png") needs vl-convert-python
```
Faceting: `.facet(facet="region:N", columns=3)`; large data: `alt.data_transformers.enable("vegafusion")`.

---

## Export checklist

* Static: `save_chart(fig, path)` → PNG (200 dpi) + SVG; close figures in loops (`plt.close(fig)`).
* Interactive: `write_html(..., include_plotlyjs="cdn")` for small files.
* Notebooks: put the insight title in the chart, not only in the markdown cell.
* Reproducibility: chart code lives in a function taking the aggregated DataFrame;
  aggregation lives in SQL or a separate function you can test.
