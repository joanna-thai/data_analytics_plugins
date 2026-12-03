"""Tests for skills/data-quality/scripts/dq_check.py (stdlib CSV + JSON config)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-quality" / "scripts" / "dq_check.py"
spec = importlib.util.spec_from_file_location("dq_check", SCRIPT)
dq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dq)

CSV = """order_id,customer_id,status,amount,email,created_at,loaded_at
1,c1,placed,10,a@x.com,2024-05-01,2024-05-31T10:00:00Z
2,c2,shipped,20,bad-email,2024-05-02,2024-05-31T11:00:00Z
2,,unknown,-5,,2030-01-01,2024-05-31 12:00:00
"""


def _run(tmp_path, checks, csv_text=CSV, extra=()):
    data = tmp_path / "d.csv"
    data.write_text(csv_text)
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"dataset": "t", "checks": checks}))
    columns, rows = dq.load_rows(data)
    return dq.run_checks(columns, rows, {"checks": checks},
                         now=dq.to_datetime("2024-06-01T00:00:00Z")), data, cfg


def status(results):
    return [r["status"] for r in results]


def test_each_check_type(tmp_path):
    res, _, _ = _run(tmp_path, [
        {"type": "row_count_min", "min": 1},
        {"type": "not_null", "column": "customer_id"},
        {"type": "unique", "columns": ["order_id"]},
        {"type": "accepted_values", "column": "status", "values": ["placed", "shipped"]},
        {"type": "range", "column": "amount", "min": 0},
        {"type": "regex", "column": "email", "pattern": r"[^@]+@[^@]+\.[^@]+"},
        {"type": "freshness", "column": "loaded_at", "max_age_hours": 24},
        {"type": "not_in_future", "column": "created_at"},
    ])
    assert status(res) == ["pass", "fail", "fail", "fail", "fail", "fail", "pass", "fail"]
    by_type = {r["type"]: r for r in res}
    assert by_type["unique"]["sample_rows"] == [2, 3]
    assert by_type["regex"]["sample_rows"] == [2]          # null email allowed by default
    assert by_type["not_null"]["sample_rows"] == [3]


def test_stale_data_fails_freshness(tmp_path):
    res, _, _ = _run(tmp_path, [{"type": "freshness", "column": "loaded_at", "max_age_hours": 1}])
    assert status(res) == ["fail"]


def test_warn_severity_and_missing_column(tmp_path):
    res, _, _ = _run(tmp_path, [
        {"type": "not_null", "column": "customer_id", "severity": "warn"},
        {"type": "not_null", "column": "does_not_exist"},
        {"type": "bogus"},
    ])
    assert status(res) == ["warn", "fail", "error"]


def test_cli_exit_codes(tmp_path, capsys):
    _, data, cfg = _run(tmp_path, [{"type": "row_count_min", "min": 1}])
    cfg.write_text(json.dumps({"checks": [{"type": "row_count_min", "min": 1}]}))
    assert dq.main([str(data), "--config", str(cfg)]) == 0
    assert "1 passed" in capsys.readouterr().out
    cfg.write_text(json.dumps({"checks": [{"type": "unique", "column": "order_id"}]}))
    assert dq.main([str(data), "--config", str(cfg), "--format", "json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["results"][0]["status"] == "fail"
    assert dq.main([str(data), "--config", str(tmp_path / "missing.json")]) == 2


def test_example_config_is_valid(tmp_path):
    cfg = json.loads((ROOT / "skills" / "data-quality" / "assets" / "checks.example.json").read_text())
    assert {c["type"] for c in cfg["checks"]} <= set(dq.CHECKS)


def test_na_not_null_by_default_but_configurable(tmp_path):
    data = tmp_path / "na.csv"
    data.write_text("id,region\n1,NA\n2,EMEA\n")
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"checks": [{"type": "not_null", "column": "region"}]}))
    assert dq.main([str(data), "--config", str(cfg), "--format", "json"]) == 0
    assert dq.main([str(data), "--config", str(cfg), "--format", "json", "--null-tokens", "NA"]) == 1
    cfg.write_text(json.dumps({"null_tokens": ["NA"], "checks": [{"type": "not_null", "column": "region"}]}))
    assert dq.main([str(data), "--config", str(cfg), "--format", "json"]) == 1
