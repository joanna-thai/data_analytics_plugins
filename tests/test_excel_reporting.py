"""Tests for skills/excel-reporting/scripts/build_excel_report.py."""
import csv
import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "excel-reporting" / "scripts" / "build_excel_report.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_excel_report", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def have(name):
    return importlib.util.find_spec(name) is not None


@pytest.fixture
def sales_csv(tmp_path):
    path = tmp_path / "sales.csv"
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["order_date", "region", "order_id", "revenue", "orders"])
        for d in range(1, 11):
            for i, region in enumerate(["North", "South", "West"]):
                w.writerow([f"2025-06-{d:02d}", region, d * 10 + i, f"{1000 + d * 10 + i:,}.50", d + i])
    return path


def test_helpers():
    mod = load_module()
    assert mod.col_letter(0) == "A" and mod.col_letter(25) == "Z" and mod.col_letter(26) == "AA"
    assert mod.parse_number("1,234.5") == 1234.5
    assert mod.parse_number("12%") == pytest.approx(0.12)
    assert mod.column_kind(["2025-01-01", "2025-02-01"]) == "date"
    assert mod.column_kind(["a", "1"]) == "text"
    assert mod.quote_sheet("It's") == "'It''s'"


def test_help():
    out = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert out.returncode == 0 and "--category-col" in out.stdout


ENGINES = [pytest.param(e, marks=pytest.mark.skipif(not have(e), reason=f"{e} not installed"))
           for e in ("xlsxwriter", "openpyxl")]


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("extra,chart", [(["--category-col", "region"], "bar"), ([], "line")])
def test_build(tmp_path, sales_csv, engine, extra, chart):
    openpyxl = pytest.importorskip("openpyxl")  # used to inspect output
    out = tmp_path / f"report_{engine}_{chart}.xlsx"
    res = subprocess.run([sys.executable, str(SCRIPT), str(sales_csv), "-o", str(out),
                          "--engine", engine, *extra], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert f"chart={chart}" in res.stdout
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames == ["README", "Data", "Summary"]
    assert "tbl_data" in wb["Data"].tables
    summary = wb["Summary"]
    # order_id is id-like and must not be summarised; revenue (col D) must be.
    assert summary["A4"].value == "revenue"
    assert summary["B4"].value == "=SUM('Data'!$D$2:$D$31)"
    if chart == "bar":
        assert summary["B11"].value.startswith("=SUMIFS(")
    assert any(n.startswith("xl/charts/chart") for n in zipfile.ZipFile(out).namelist())


def test_errors(tmp_path, sales_csv):
    res = subprocess.run([sys.executable, str(SCRIPT), str(sales_csv), "-o", str(tmp_path / "x.csv")],
                         capture_output=True, text=True)
    assert res.returncode == 2
    res = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "missing.csv")],
                         capture_output=True, text=True)
    assert res.returncode == 2
