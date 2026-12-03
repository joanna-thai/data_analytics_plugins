#!/usr/bin/env python3
"""Build a stakeholder-ready Excel report from a CSV.

Creates an .xlsx with:
  * README sheet   - title, source, generation time, sheet guide
  * Data sheet     - formatted Excel Table, typed numbers/dates, frozen header,
                     data bars on the first metric
  * Summary sheet  - live formulas (SUM/AVERAGE/MIN/MAX/COUNT per metric and,
                     with --category-col, a SUMIFS breakdown per category)
  * a native, editable Excel chart (line over time or bar by category)

Engines: xlsxwriter (preferred) or openpyxl (fallback). Standard library only
otherwise.

Examples:
  python3 build_excel_report.py sales.csv -o sales.xlsx --date-col order_date
  python3 build_excel_report.py sales.csv -o by_region.xlsx --category-col region \
      --value-cols revenue orders --chart bar --title "Revenue by region"
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from pathlib import Path

EXCEL_MAX_ROWS = 1_048_576
DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d",
                "%d/%m/%Y", "%m/%d/%Y", "%Y-%m")
NUM_RE = re.compile(r"^[-+]?(\d{1,3}(,\d{3})+|\d*)(\.\d+)?([eE][-+]?\d+)?$")


# ----------------------------------------------------------------------------- parsing
def parse_number(text: str):
    t = text.strip().replace(" ", "")
    if not t:
        return None
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    if t.startswith("$") or t.startswith("€") or t.startswith("£"):
        t = t[1:]
    if not NUM_RE.match(t) or t in ("", ".", "-", "+"):
        raise ValueError(text)
    v = float(t.replace(",", ""))
    return v / 100 if pct else v


def parse_date(text: str):
    t = text.strip()
    if not t:
        return None
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(t, fmt)
        except ValueError:
            continue
    raise ValueError(text)


def column_kind(values: list[str]) -> str:
    non_empty = [v for v in values if v.strip()]
    if not non_empty:
        return "text"
    for kind, parser in (("number", parse_number), ("date", parse_date)):
        try:
            for v in non_empty:
                parser(v)
            return kind
        except ValueError:
            continue
    return "text"


def load_csv(path: Path, delimiter: str | None):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        sample = fh.read(65536)
        fh.seek(0)
        if delimiter is None:
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            except csv.Error:
                delimiter = ","
        reader = csv.reader(fh, delimiter=delimiter)
        header = next(reader)
        rows = [r + [""] * (len(header) - len(r)) for r in reader if any(c.strip() for c in r)]
    if len(rows) + 1 > EXCEL_MAX_ROWS:
        raise SystemExit(
            f"error: {len(rows):,} rows exceed Excel's limit of {EXCEL_MAX_ROWS:,}. "
            "Aggregate first, split by period into several files, or deliver Parquet/CSV "
            "plus an Excel summary.")
    header = [h.strip() or f"column_{i + 1}" for i, h in enumerate(header)]
    kinds = [column_kind([r[i] for r in rows]) for i in range(len(header))]
    typed = []
    for r in rows:
        out = []
        for i, kind in enumerate(kinds):
            raw = r[i]
            if kind == "number":
                out.append(parse_number(raw))
            elif kind == "date":
                out.append(parse_date(raw))
            else:
                out.append(raw)
        typed.append(out)
    return header, kinds, typed


# ----------------------------------------------------------------------------- helpers
def col_letter(idx: int) -> str:
    """0-based column index -> Excel letters."""
    s, idx = "", idx + 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def quote_sheet(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def number_format(values) -> str:
    nums = [v for v in values if isinstance(v, (int, float))]
    if nums and all(0 <= abs(v) <= 1 for v in nums) and any(v != int(v) for v in nums):
        return "0.0%"
    if nums and all(float(v).is_integer() for v in nums):
        return "#,##0"
    return "#,##0.00"


def plan(args, header, kinds, rows):
    """Decide metric columns, category/date columns and summary layout."""
    def find(name):
        if name is None:
            return None
        if name not in header:
            raise SystemExit(f"error: column '{name}' not in CSV header {header}")
        return header.index(name)

    date_idx = find(args.date_col)
    if date_idx is None and args.chart in ("auto", "line"):
        date_idx = next((i for i, k in enumerate(kinds) if k == "date"), None)
    cat_idx = find(args.category_col)
    if args.value_cols:
        value_idx = [find(c) for c in args.value_cols]
        bad = [header[i] for i in value_idx if kinds[i] != "number"]
        if bad:
            raise SystemExit(f"error: value columns must be numeric: {bad}")
    else:
        id_like = re.compile(r"(^|_)(id|key|code|zip|postcode|year|month|day|week)$", re.I)
        value_idx = [i for i, k in enumerate(kinds)
                     if k == "number" and i not in (date_idx, cat_idx) and not id_like.search(header[i])]
    if not value_idx:
        raise SystemExit("error: no numeric columns found; pass --value-cols")
    chart = args.chart
    if chart == "auto":
        chart = "bar" if cat_idx is not None else ("line" if date_idx is not None else "bar")
    categories = []
    if cat_idx is not None:
        seen = {}
        for r in rows:
            seen.setdefault(str(r[cat_idx]), None)
        categories = list(seen)[: args.max_categories]
    return {"date_idx": date_idx, "cat_idx": cat_idx, "value_idx": value_idx[:6],
            "chart": chart, "categories": categories}


# ----------------------------------------------------------------------------- content model
def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def cached_results(header, rows, p, cells):
    """Pre-compute what each Summary formula evaluates to.

    xlsxwriter stores this as the formula's cached result, so file previews (Finder,
    Outlook, Slack, Google Drive) and libraries that don't recalculate show real numbers
    instead of 0. Excel still recalculates on open.
    """
    out = {}
    cat_rows = {}
    for (r, c, v, _style) in cells:
        if not (isinstance(v, str) and v.startswith("=")):
            continue
        func = v[1:v.index("(")]
        if func == "SUMIFS":
            label = next(val for (rr, cc, val, _s) in cells if rr == r and cc == 0)
            vi = p["value_idx"][c - 1]
            ci = p["cat_idx"]
            key = (ci, vi)
            if key not in cat_rows:
                agg = {}
                for row in rows:
                    x = _num(row[vi]) if vi < len(row) else None
                    if x is not None:
                        agg[str(row[ci])] = agg.get(str(row[ci]), 0) + x
                cat_rows[key] = agg
            out[(r, c)] = cat_rows[key].get(str(label), 0)
            continue
        vi = p["value_idx"][r - 3]
        nums = [x for x in (_num(row[vi]) for row in rows if vi < len(row)) if x is not None]
        if not nums:
            out[(r, c)] = 0
        elif func == "SUM":
            out[(r, c)] = sum(nums)
        elif func == "AVERAGE":
            out[(r, c)] = sum(nums) / len(nums)
        elif func == "MIN":
            out[(r, c)] = min(nums)
        elif func == "MAX":
            out[(r, c)] = max(nums)
        elif func == "COUNT":
            out[(r, c)] = len(nums)
    return out


def summary_cells(header, rows, p, data_sheet="Data"):
    """Return list of (row, col, value_or_formula, style) for the Summary sheet."""
    n = len(rows)
    first, last = 2, n + 1  # data rows in Excel (1-based, header in row 1)
    ds = quote_sheet(data_sheet)
    cells = [(0, 0, "Summary (live formulas — update automatically if Data changes)", "title")]
    cells.append((2, 0, "Metric", "header"))
    stats = ["Total", "Average", "Min", "Max", "Count"]
    funcs = ["SUM", "AVERAGE", "MIN", "MAX", "COUNT"]
    for j, s in enumerate(stats):
        cells.append((2, j + 1, s, "header"))
    for i, vi in enumerate(p["value_idx"]):
        rng = f"{ds}!${col_letter(vi)}${first}:${col_letter(vi)}${last}"
        cells.append((3 + i, 0, header[vi], "label"))
        for j, f in enumerate(funcs):
            cells.append((3 + i, j + 1, f"={f}({rng})", "count" if f == "COUNT" else f"num:{vi}"))
    breakdown = None
    if p["cat_idx"] is not None and p["categories"]:
        top = 3 + len(p["value_idx"]) + 2
        ci = p["cat_idx"]
        crng = f"{ds}!${col_letter(ci)}${first}:${col_letter(ci)}${last}"
        cells.append((top, 0, f"Breakdown by {header[ci]}", "title"))
        cells.append((top + 1, 0, header[ci], "header"))
        for j, vi in enumerate(p["value_idx"]):
            cells.append((top + 1, j + 1, header[vi], "header"))
        for k, cat in enumerate(p["categories"]):
            r = top + 2 + k
            cells.append((r, 0, cat, "label"))
            for j, vi in enumerate(p["value_idx"]):
                vrng = f"{ds}!${col_letter(vi)}${first}:${col_letter(vi)}${last}"
                cells.append((r, j + 1, f"=SUMIFS({vrng},{crng},$A${r + 1})", f"num:{vi}"))
        breakdown = {"header_row": top + 1, "first_row": top + 2,
                     "last_row": top + 1 + len(p["categories"])}
    return cells, breakdown


def readme_rows(args, header, kinds, rows, p):
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    return [
        (args.title, "title"),
        ("", None),
        (f"Source file: {Path(args.csv).name}", None),
        (f"Generated: {now} by build_excel_report.py", None),
        (f"Rows: {len(rows):,} · Columns: {len(header)}", None),
        ("", None),
        ("Sheets", "header"),
        ("Data — the full dataset as an Excel Table (filter/sort with the header arrows).", None),
        ("Summary — totals and breakdowns as live formulas referencing Data.", None),
        (f"Chart — native Excel {p['chart']} chart; right-click to edit.", None),
        ("", None),
        ("Columns", "header"),
        *[(f"{h} ({k})", None) for h, k in zip(header, kinds)],
        ("", None),
        ("Notes / caveats: <add definitions, filters and known data issues here>", None),
    ]


# ----------------------------------------------------------------------------- xlsxwriter
def build_xlsxwriter(out, args, header, kinds, rows, p):
    import xlsxwriter

    wb = xlsxwriter.Workbook(str(out), {"remove_timezone": True})
    f_title = wb.add_format({"bold": True, "font_size": 14})
    f_header = wb.add_format({"bold": True, "bg_color": "#DDEBF7", "border": 1})
    f_date = wb.add_format({"num_format": "yyyy-mm-dd"})
    f_count = wb.add_format({"num_format": "#,##0"})
    num_fmts = {i: wb.add_format({"num_format": number_format([r[i] for r in rows])})
                for i, k in enumerate(kinds) if k == "number"}

    ws = wb.add_worksheet("README")
    for r, (text, style) in enumerate(readme_rows(args, header, kinds, rows, p)):
        ws.write(r, 0, text, {"title": f_title, "header": f_header}.get(style))
    ws.set_column(0, 0, 90)

    wd = wb.add_worksheet("Data")
    n = len(rows)
    for i, kind in enumerate(kinds):
        width = max(len(header[i]) + 4, 12)
        wd.set_column(i, i, width, f_date if kind == "date" else num_fmts.get(i))
    for r, row in enumerate(rows, start=1):
        for c, v in enumerate(row):
            if v is None or v == "":
                continue
            if kinds[c] == "date":
                wd.write_datetime(r, c, v, f_date)
            elif kinds[c] == "number":
                wd.write_number(r, c, v, num_fmts[c])
            else:
                wd.write_string(r, c, str(v))
    wd.add_table(0, 0, max(n, 1), len(header) - 1, {
        "name": "tbl_data", "style": "Table Style Medium 2",
        "columns": [{"header": h} for h in header]})
    wd.freeze_panes(1, 0)
    if n:
        vi = p["value_idx"][0]
        wd.conditional_format(1, vi, n, vi, {"type": "data_bar", "bar_color": "#5B9BD5",
                                             "bar_solid": True})

    wsum = wb.add_worksheet("Summary")
    cells, breakdown = summary_cells(header, rows, p)
    cached = cached_results(header, rows, p, cells)
    for r, c, v, style in cells:
        fmt = {"title": f_title, "header": f_header, "count": f_count}.get(style)
        if style and style.startswith("num:"):
            fmt = num_fmts[int(style[4:])]
        if isinstance(v, str) and v.startswith("="):
            wsum.write_formula(r, c, v, fmt, cached.get((r, c), 0))
        else:
            wsum.write(r, c, v, fmt)
    wsum.set_column(0, 0, 28)
    wsum.set_column(1, 6, 16)

    chart = wb.add_chart({"type": "column" if p["chart"] == "bar" else "line"})
    if p["chart"] == "bar" and breakdown:
        for j, vi in enumerate(p["value_idx"]):
            chart.add_series({
                "name": ["Summary", breakdown["header_row"], j + 1],
                "categories": ["Summary", breakdown["first_row"], 0, breakdown["last_row"], 0],
                "values": ["Summary", breakdown["first_row"], j + 1, breakdown["last_row"], j + 1]})
    else:
        x_idx = p["date_idx"] if p["date_idx"] is not None else 0
        for vi in p["value_idx"]:
            chart.add_series({
                "name": ["Data", 0, vi],
                "categories": ["Data", 1, x_idx, max(n, 1), x_idx],
                "values": ["Data", 1, vi, max(n, 1), vi]})
        if p["date_idx"] is not None:
            chart.set_x_axis({"date_axis": True, "num_format": "yyyy-mm-dd"})
    chart.set_title({"name": args.title})
    chart.set_legend({"position": "bottom"} if len(p["value_idx"]) > 1 else {"none": True})
    chart.set_size({"width": 760, "height": 380})
    anchor_row = (breakdown["last_row"] + 3) if breakdown else len(p["value_idx"]) + 6
    wsum.insert_chart(anchor_row, 0, chart)
    wb.close()


# ----------------------------------------------------------------------------- openpyxl
def build_openpyxl(out, args, header, kinds, rows, p):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, Reference
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.table import Table, TableStyleInfo

    bold = Font(bold=True)
    title_font = Font(bold=True, size=14)
    fill = PatternFill("solid", fgColor="DDEBF7")
    num_fmts = {i: number_format([r[i] for r in rows]) for i, k in enumerate(kinds) if k == "number"}

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    for r, (text, style) in enumerate(readme_rows(args, header, kinds, rows, p), start=1):
        cell = ws.cell(row=r, column=1, value=text)
        if style == "title":
            cell.font = title_font
        elif style == "header":
            cell.font, cell.fill = bold, fill
    ws.column_dimensions["A"].width = 90

    wd = wb.create_sheet("Data")
    wd.append(header)
    for row in rows:
        wd.append([None if v == "" else v for v in row])
    n = len(rows)
    for i, kind in enumerate(kinds):
        letter = col_letter(i)
        wd.column_dimensions[letter].width = max(len(header[i]) + 4, 12)
        fmt = "yyyy-mm-dd" if kind == "date" else num_fmts.get(i)
        if fmt:
            for (cell,) in wd.iter_rows(min_row=2, max_row=n + 1, min_col=i + 1, max_col=i + 1):
                cell.number_format = fmt
    ref = f"A1:{col_letter(len(header) - 1)}{max(n, 1) + 1}"
    table = Table(displayName="tbl_data", ref=ref)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    wd.add_table(table)
    wd.freeze_panes = "A2"
    if n:
        L = col_letter(p["value_idx"][0])
        wd.conditional_formatting.add(f"{L}2:{L}{n + 1}",
                                      DataBarRule(start_type="min", end_type="max", color="5B9BD5"))

    wsum = wb.create_sheet("Summary")
    cells, breakdown = summary_cells(header, rows, p)
    for r, c, v, style in cells:
        cell = wsum.cell(row=r + 1, column=c + 1, value=v)
        if style == "title":
            cell.font = title_font
        elif style == "header":
            cell.font, cell.fill = bold, fill
        elif style == "count":
            cell.number_format = "#,##0"
        elif style and style.startswith("num:"):
            cell.number_format = num_fmts[int(style[4:])]
    wsum.column_dimensions["A"].width = 28
    for c in "BCDEFG":
        wsum.column_dimensions[c].width = 16

    if p["chart"] == "bar" and breakdown:
        chart = BarChart()
        chart.type = "col"
        data = Reference(wsum, min_col=2, max_col=1 + len(p["value_idx"]),
                         min_row=breakdown["header_row"] + 1, max_row=breakdown["last_row"] + 1)
        cats = Reference(wsum, min_col=1, min_row=breakdown["first_row"] + 1,
                         max_row=breakdown["last_row"] + 1)
    else:
        chart = LineChart()
        x_idx = p["date_idx"] if p["date_idx"] is not None else 0
        data = None
        for vi in p["value_idx"]:
            ref_v = Reference(wd, min_col=vi + 1, min_row=1, max_row=max(n, 1) + 1)
            chart.add_data(ref_v, titles_from_data=True)
        cats = Reference(wd, min_col=x_idx + 1, min_row=2, max_row=max(n, 1) + 1)
        if p["date_idx"] is not None:
            chart.x_axis.number_format = "yyyy-mm-dd"
    if data is not None:
        chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.title = args.title
    chart.width, chart.height = 20, 10
    if len(p["value_idx"]) == 1:
        chart.legend = None
    anchor_row = (breakdown["last_row"] + 4) if breakdown else len(p["value_idx"]) + 7
    wsum.add_chart(chart, f"A{anchor_row}")
    # openpyxl cannot store cached formula results: ask Excel to recalculate on open.
    # Previews that don't calculate will show blanks — prefer xlsxwriter for shared files.
    from openpyxl.workbook.properties import CalcProperties
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    wb.save(out)


# ----------------------------------------------------------------------------- main
def pick_engine(requested: str) -> str:
    order = ["xlsxwriter", "openpyxl"] if requested == "auto" else [requested]
    for name in order:
        try:
            __import__(name)
            return name
        except ImportError:
            continue
    raise SystemExit("error: neither xlsxwriter nor openpyxl is installed. "
                     "Install one: pip install xlsxwriter  (or: pip install openpyxl)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="input CSV file (UTF-8; delimiter auto-detected)")
    ap.add_argument("-o", "--output", help="output .xlsx (default: <csv stem>.xlsx)")
    ap.add_argument("--title", default=None, help="report/chart title")
    ap.add_argument("--date-col", help="date column for the x-axis of a line chart")
    ap.add_argument("--category-col", help="category column for a SUMIFS breakdown + bar chart")
    ap.add_argument("--value-cols", nargs="+", help="numeric metric columns (default: all numeric, max 6)")
    ap.add_argument("--chart", choices=["auto", "line", "bar"], default="auto")
    ap.add_argument("--engine", choices=["auto", "xlsxwriter", "openpyxl"], default="auto")
    ap.add_argument("--delimiter", default=None, help="CSV delimiter (default: sniff)")
    ap.add_argument("--max-categories", type=int, default=50)
    args = ap.parse_args(argv)

    src = Path(args.csv)
    if not src.is_file():
        print(f"error: {src} not found", file=sys.stderr)
        return 2
    out = Path(args.output) if args.output else src.with_suffix(".xlsx")
    if out.suffix.lower() != ".xlsx":
        print("error: output must end with .xlsx", file=sys.stderr)
        return 2
    args.title = args.title or src.stem.replace("_", " ").title()
    engine = pick_engine(args.engine)
    header, kinds, rows = load_csv(src, args.delimiter)
    p = plan(args, header, kinds, rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    (build_xlsxwriter if engine == "xlsxwriter" else build_openpyxl)(out, args, header, kinds, rows, p)
    print(f"wrote {out} ({len(rows):,} rows, engine={engine}, chart={p['chart']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
