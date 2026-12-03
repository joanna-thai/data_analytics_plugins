# Python → Excel patterns

## pandas + xlsxwriter (most common)

```python
import pandas as pd

with pd.ExcelWriter("report.xlsx", engine="xlsxwriter",
                    datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
    df.to_excel(xw, sheet_name="Data", index=False)
    wb, ws = xw.book, xw.sheets["Data"]
    nrows, ncols = df.shape

    # Excel Table over the written range (header row 0)
    ws.add_table(0, 0, nrows, ncols - 1, {
        "name": "tbl_data", "style": "Table Style Medium 2",
        "columns": [{"header": c} for c in df.columns]})
    ws.freeze_panes(1, 0)

    money = wb.add_format({"num_format": "$#,##0"})
    pct = wb.add_format({"num_format": "0.0%"})
    ws.set_column(df.columns.get_loc("revenue"), df.columns.get_loc("revenue"), 14, money)
    ws.set_column(df.columns.get_loc("margin"), df.columns.get_loc("margin"), 10, pct)
    ws.autofit()                                  # xlsxwriter ≥ 3.0.2

    # Conditional formatting: highlight negative growth, data bars on revenue
    g = df.columns.get_loc("growth")
    ws.conditional_format(1, g, nrows, g, {"type": "cell", "criteria": "<", "value": 0,
                                           "format": wb.add_format({"font_color": "#D55E00"})})
    r = df.columns.get_loc("revenue")
    ws.conditional_format(1, r, nrows, r, {"type": "data_bar", "bar_color": "#0072B2", "bar_solid": True})
```

Write text IDs safely: `df["zip"] = df["zip"].astype(str)` and set a text format
(`{"num_format": "@"}`) on that column.

## Summary sheet with live formulas

```python
summ = wb.add_worksheet("Summary")
bold = wb.add_format({"bold": True})
summ.write("A1", "KPI", bold); summ.write("B1", "Value", bold)
summ.write("A2", "Revenue");      summ.write_formula("B2", "=SUM(tbl_data[revenue])", money)
summ.write("A3", "Orders");       summ.write_formula("B3", "=SUM(tbl_data[orders])")
summ.write("A4", "AOV");          summ.write_formula("B4", "=IF(B3=0,NA(),B2/B3)", money)

# breakdown with SUMIFS per category (categories written as values)
for i, region in enumerate(sorted(df["region"].unique()), start=7):
    summ.write(f"A{i}", region)
    summ.write_formula(f"B{i}", f'=SUMIFS(tbl_data[revenue],tbl_data[region],A{i})', money)
```

Dynamic arrays (Microsoft 365) from xlsxwriter: `summ.write_dynamic_array_formula("D2", "=SORT(UNIQUE(tbl_data[region]))")`.
Named input: `wb.define_name("Target_Growth", "=Assumptions!$B$2")`.

## Native charts (xlsxwriter)

```python
chart = wb.add_chart({"type": "line"})            # column, bar, line, area, pie, scatter, doughnut, radar, stock
chart.add_series({
    "name": "Revenue",
    "categories": ["Data", 1, 0, nrows, 0],       # [sheet, first_row, first_col, last_row, last_col]
    "values":     ["Data", 1, r, nrows, r],
    "line": {"color": "#0072B2", "width": 2.25},
})
chart.set_title({"name": "Revenue grew 12% in Q2"})
chart.set_x_axis({"date_axis": True, "num_format": "mmm yy", "major_gridlines": {"visible": False}})
chart.set_y_axis({"num_format": '$#,##0,"k"', "major_gridlines": {"visible": True, "line": {"color": "#E5E5E5"}}})
chart.set_legend({"none": True})
chart.set_size({"width": 760, "height": 380})
summ.insert_chart("D2", chart)

# Combo: columns + line on secondary axis (only for e.g. Pareto)
col = wb.add_chart({"type": "column"}); line = wb.add_chart({"type": "line"})
line.add_series({"values": [...], "y2_axis": True}); col.combine(line)
```

Highlight one bar: `"points": [None, None, {"fill": {"color": "#0072B2"}}]` with
grey default fill. Data labels: `"data_labels": {"value": True, "num_format": "#,##0"}`.

## openpyxl: edit an existing template

```python
from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference

wb = load_workbook("template.xlsx")             # keeps styles; drops unsupported parts (some charts/images)
ws = wb["Data"]
ws.delete_rows(2, ws.max_row)                   # clear old data, keep header
for row in df.itertuples(index=False):
    ws.append(list(row))
tbl = ws.tables["tbl_data"]
tbl.ref = f"A1:{ws.cell(row=1, column=df.shape[1]).column_letter}{len(df) + 1}"   # resize Table

chart = BarChart(); chart.type = "bar"; chart.title = "Revenue by region"
chart.add_data(Reference(ws, min_col=3, min_row=1, max_row=len(df) + 1), titles_from_data=True)
chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=len(df) + 1))
wb["Summary"].add_chart(chart, "E2")
wb.save("report_2025-06.xlsx")
```

Caveat: openpyxl does not preserve existing charts/images/pivots from loaded
files reliably — for templates with charts, keep chart-bearing sheets pointing at
Table ranges and only rewrite the data, or generate fresh with xlsxwriter.

## Large outputs

* `xlsxwriter.Workbook(path, {"constant_memory": True})` — rows must be written in order.
* `openpyxl.Workbook(write_only=True)` for streaming writes.
* > 1,048,575 data rows: split per month/region into sheets or files, or ship
  Parquet/CSV + an aggregated Excel summary.

## Recalculation and checks

* Excel recalculates formulas on open; files written by Python have no cached
  values. To read computed values programmatically, recalc via LibreOffice:
  `soffice --headless --convert-to xlsx --outdir out/ report.xlsx`, then
  `load_workbook(path, data_only=True)`.
* Sanity test: reload with openpyxl, assert sheet names, table refs, formulas
  (`ws["B2"].value.startswith("=")`), and presence of `xl/charts/chart*.xml` in the zip.
