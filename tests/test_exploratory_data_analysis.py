"""Tests for skills/exploratory-data-analysis/scripts/profile_data.py (stdlib CSV/JSONL paths)."""
import importlib.util
import json
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / "skills" / "exploratory-data-analysis"
          / "scripts" / "profile_data.py")
spec = importlib.util.spec_from_file_location("profile_data", SCRIPT)
pdm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pdm)

CSV = """order_id,customer_email,amount,country,order_date,zip,constant
1,a@x.com,10.5,US,2024-01-01,01234,x
2,b@x.com,20,us ,2024-01-02,02345,x
3,c@x.com,-1,UK,2024-01-03,,x
4,d@x.com,1000,US,2024-01-05,03456,x
5,,15,DE,2024-02-01,04567,x
"""


def _profile(tmp_path, text=CSV, name="t.csv"):
    p = tmp_path / name
    p.write_text(text)
    assert pdm.main([str(p), "--format", "json", "--out", str(tmp_path / "r.json")]) == 0
    return json.loads((tmp_path / "r.json").read_text())


def test_types_and_keys(tmp_path):
    r = _profile(tmp_path)
    cols = {c["name"]: c for c in r["columns"]}
    assert r["rows"] == 5
    assert cols["order_id"]["type"] == "integer"
    assert cols["amount"]["type"] == "float"
    assert cols["order_date"]["type"] == "date"
    assert cols["zip"]["type"] == "string"          # zero-padded codes stay text
    assert "order_id" in r["candidate_keys"]
    assert "amount" not in r["candidate_keys"]      # floats are not keys


def test_flags(tmp_path):
    cols = {c["name"]: c for c in _profile(tmp_path)["columns"]}
    assert any("PII" in f for f in cols["customer_email"]["flags"])
    assert all(v == "<redacted>" for v, _ in cols["customer_email"]["top"])
    assert any("variants" in f for f in cols["country"]["flags"])
    assert any("whitespace" in f for f in cols["country"]["flags"])
    assert "constant" in cols["constant"]["flags"]
    assert cols["customer_email"]["null_pct"] == 20.0
    assert cols["amount"]["n_negative"] == 1


def test_markdown_report(tmp_path, capsys):
    p = tmp_path / "t.csv"
    p.write_text(CSV)
    assert pdm.main([str(p)]) == 0
    out = capsys.readouterr().out
    assert "# Data profile" in out and "## Suspicious columns" in out and "| `amount` |" in out


def test_jsonl_and_sampling(tmp_path):
    lines = "\n".join(json.dumps({"id": i, "v": i % 3, "tags": ["a"]}) for i in range(1000))
    p = tmp_path / "d.jsonl"
    p.write_text(lines)
    assert pdm.main([str(p), "--format", "json", "--sample", "100", "--out", str(tmp_path / "o.json")]) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["rows"] == 1000 and r["rows_profiled"] == 100


def test_semicolon_csv_and_duplicates(tmp_path):
    r = _profile(tmp_path, "a;b\n1;x\n1;x\n2;y\n", name="s.csv")
    assert r["exact_duplicate_rows"] == 1
    assert r["candidate_keys"] == []


def test_missing_file_returns_2(tmp_path):
    assert pdm.main([str(tmp_path / "nope.csv")]) == 2


NA_CSV = "id,region\n1,NA\n2,EMEA\n3,NA\n4,\n"


def test_na_is_a_value_by_default_and_flagged(tmp_path):
    r = _profile(tmp_path, NA_CSV)
    region = {c["name"]: c for c in r["columns"]}["region"]
    assert region["nulls"] == 1                      # only the empty string
    assert any("null-like text 'NA'" in f for f in region["flags"])


def test_null_tokens_opt_in(tmp_path):
    p = tmp_path / "na.csv"
    p.write_text(NA_CSV)
    out = tmp_path / "r2.json"
    assert pdm.main([str(p), "--format", "json", "--out", str(out), "--null-tokens", "NA"]) == 0
    region = {c["name"]: c for c in json.loads(out.read_text())["columns"]}["region"]
    assert region["nulls"] == 3
    # the option must not leak into the next call
    r = _profile(tmp_path, NA_CSV)
    assert {c["name"]: c for c in r["columns"]}["region"]["nulls"] == 1
