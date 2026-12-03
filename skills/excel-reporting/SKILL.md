---
name: excel-reporting
description: >-
  Produce stakeholder-ready Excel workbooks from Python (openpyxl or xlsxwriter)
  and do analysis natively in Excel: formatted Tables, named ranges, live formulas
  instead of hard-coded numbers, native editable Excel charts (not pasted images),
  conditional formatting, number formats, freeze panes, README/Data/Summary sheet
  structure, pivot-table alternatives, staying under the 1,048,576-row limit, and
  modern Excel functions (XLOOKUP, LET, LAMBDA, FILTER, UNIQUE, dynamic arrays,
  Power Query, PivotTables). Use when the user wants an .xlsx export, an Excel
  report, chart or dashboard, a spreadsheet for finance or business users, Excel
  formulas, or when bi_tool is excel.
---

# Excel reporting

Deliver workbooks that business users can trust, audit and extend: data in a
Table, logic in formulas, charts native and editable, assumptions documented.

## Project context first

Read `DATA_CONTEXT.md`: `bi_tool: excel` (or Excel as an export target),
`Conventions → Chart style` (brand colors), `Where outputs go`, fiscal calendar,
and `Sensitive data` (never ship row-level PII in a workbook that will be
emailed — aggregate or mask first). If missing, suggest `/da-setup`.

## Workflow

1. **Agree the deliverable**: audience, questions answered, refresh cadence
   (one-off vs recurring), whether recipients will edit/extend it, file size limits.
2. **Prepare data upstream** (SQL/pandas): final grain, clean types, sorted,
   business column names. Aggregate if rows > ~200k (usability) and **must**
   aggregate/split if rows ≥ 1,048,576 (hard limit incl. header).
3. **Start from the script, not a blank workbook.** It already applies the rules below
   (Table, live formulas with cached results, native chart, README). Customise its
   output instead of re-writing workbook code by hand. `da-excel-report` is the same
   script on PATH in Claude Code:
   ```bash
   python3 <this-skill-dir>/scripts/build_excel_report.py data.csv -o report.xlsx \
       --date-col order_date --category-col region --value-cols revenue orders \
       --title "Revenue by region, June 2025"
   ```
   Produces README + Data (Table, formats, frozen header, data bars) + Summary
   (SUM/AVERAGE/MIN/MAX/COUNT and SUMIFS breakdown as live formulas) + a native chart.
4. **Customise** with the engine patterns below (extra sheets, KPI blocks,
   conditional formatting, brand colors).
5. **Verify**: open the file (or reload with openpyxl) — formulas present, totals
   reconcile with the source query, charts reference the right ranges, no `#REF!`,
   numbers formatted, README filled with definitions and caveats.

## Workbook structure

| Sheet | Contents |
|-------|----------|
| `README` | Title, purpose, data source + extraction time, filters, metric definitions, caveats, owner/contact, sheet guide |
| `Summary` / `Dashboard` | KPIs and breakdowns as **formulas** referencing Data, plus native charts |
| `Data` | One Excel Table (`tbl_data`) at a single grain, typed columns, frozen header |
| `Lookups` / `Assumptions` | Inputs users may change (targets, FX rates) — colored input cells |
| `Calc` (optional) | Intermediate calculations, hidden only if truly noise |

## Rules

* **Formulas, not pasted values**, for anything derived: totals, ratios, shares,
  variances. Users audit by clicking a cell. Compute in Python only what Excel
  can't (model outputs) and label it as static.
* **Excel Tables** (`Ctrl+T` / `add_table`) for data: auto-expanding ranges,
  structured references (`=SUM(tbl_data[revenue])`), filter buttons, banding.
* **Named ranges** for single inputs (`Target_Growth`), used in formulas.
* **Native charts** built from cell ranges — editable, theme-aware, update with
  data. Images (matplotlib PNG) only for chart types Excel lacks, labelled static.
* **Cached formula results**: with xlsxwriter pass the computed value
  (`write_formula(r, c, "=SUM(...)", fmt, value)`), otherwise previews (Finder, Outlook,
  Slack, Drive) and pandas/openpyxl readers see 0. openpyxl can't store them: set
  `wb.calculation.fullCalcOnLoad = True` and prefer xlsxwriter for shared files.
* **Chart honesty**: column/bar value axes start at 0; a line chart may zoom, but say
  so in the title or axis label. Never encode meaning with red vs green alone; use the
  colourblind-safe palette from `data-visualization` (blue/orange, or grey + one accent).
* **Number formats** instead of rounding values: `#,##0`, `#,##0.00`, `0.0%`,
  `$#,##0,"k"` (thousands), `yyyy-mm-dd`. Store percentages as fractions.
* **Dates as real dates** (serials with a format), never text.
* **Freeze panes** under headers; reasonable column widths; no merged cells in data
  areas (they break sort/filter); wrap only header text.
* **Conditional formatting** for exceptions (red/amber thresholds, data bars,
  top-N) — sparingly, colorblind-safe, with a legend note.
* **Input cells** visually distinct (light yellow fill, blue font) and protected
  sheets for formulas when the workbook is a model.
* **No hidden surprises**: no hidden rows of data, no external links, no volatile
  `INDIRECT`/`OFFSET` unless needed, no macros unless agreed (.xlsm).
* **Large data**: > 1,048,576 rows → aggregate, split into period files, or deliver
  CSV/Parquet + Excel summary; consider the Data Model (Power Pivot) for analysts.

## openpyxl vs xlsxwriter

| Need | xlsxwriter | openpyxl |
|------|-----------|----------|
| Create new workbook, rich formatting, charts | ✅ best (fast, complete chart API) | ✅ |
| Read or modify an existing workbook / template | ❌ write-only | ✅ |
| Very large writes | ✅ `constant_memory` mode | ⚠️ use `write_only=True` |
| Formula results cached | ❌ (Excel recalcs on open) | ❌ (same) |
| pandas integration | `df.to_excel(writer, engine="xlsxwriter")` | `engine="openpyxl"` |

Neither computes formulas — Excel does on open. If downstream code must read
values, also write them (or recalc via LibreOffice headless: `soffice --headless
--convert-to xlsx`).

Code patterns (pandas + xlsxwriter, formats, charts, conditional formatting,
templates with openpyxl): [references/python-excel.md](references/python-excel.md).

## Excel-native analysis (when the user works in Excel)

* Lookups: `XLOOKUP(key, lookup_col, return_col, "not found", 0)` (exact match),
  not `VLOOKUP` with column indexes.
* Dynamic arrays: `UNIQUE`, `SORT`, `SORTBY`, `FILTER`, `SEQUENCE`; spill refs `A2#`.
* Readability: `LET(x, …, y, …, calc)`; reusable logic with `LAMBDA` in Name Manager.
* Aggregation: `SUMIFS`/`COUNTIFS`/`AVERAGEIFS`; `GROUPBY`/`PIVOTBY` in current
  Microsoft 365 builds (verify availability for the audience's version).
* Safe division: `IFERROR(a/b, 0)` hides errors — prefer `IF(b=0, NA(), a/b)` or
  explicit handling so problems stay visible.
* **PivotTables** for exploratory slicing; source = a Table; add slicers/timelines.
  Python libraries can't create real PivotTables reliably — build a
  `SUMIFS`/`PIVOTBY` summary, or write a pandas `pivot_table` result as static data.
* **Power Query** (Data → Get Data) for repeatable imports/cleaning in Excel; keep
  steps documented; refresh with *Refresh All*.

Formula cookbook: [references/excel-formulas.md](references/excel-formulas.md).

## Pitfalls

* Floats like `0.1+0.2` displayed with long decimals — set number formats.
* Leading zeros (IDs, ZIP codes) lost — write such columns as text.
* Timezone-aware datetimes rejected — convert to naive local/UTC first (state which).
* Sheet names > 31 chars or containing `[]:*?/\` fail.
* CSV opened directly in Excel mangles dates/IDs — always ship .xlsx.
* `build_excel_report.py` treats `*_id`, `*_key`, `year`, `month` numeric columns
  as identifiers (not summed); ambiguous dates like `01/02/2025` parse as
  day-first — pass ISO dates.

## References

* [scripts/build_excel_report.py](scripts/build_excel_report.py) — CSV → formatted
  report with formulas + native chart (`--help`).
* [references/python-excel.md](references/python-excel.md) — xlsxwriter/openpyxl/
  pandas patterns: formats, tables, charts, conditional formats, templates.
* [references/excel-formulas.md](references/excel-formulas.md) — XLOOKUP, LET,
  LAMBDA, dynamic arrays, date and finance formulas, PivotTable and Power Query tips.
