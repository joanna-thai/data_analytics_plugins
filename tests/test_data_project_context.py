"""Tests for skills/data-project-context/scripts/detect_stack.py."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-project-context" / "scripts" / "detect_stack.py"
spec = importlib.util.spec_from_file_location("detect_stack", SCRIPT)
detect_stack = importlib.util.module_from_spec(spec)
sys.modules["detect_stack"] = detect_stack
spec.loader.exec_module(detect_stack)


def test_detects_snowflake_pandas_and_env_var_names(tmp_path):
    (tmp_path / "requirements.txt").write_text("pandas>=2\nsnowflake-connector-python\nplotly\n")
    (tmp_path / "q.sql").write_text("select * from t qualify row_number() over (partition by a order by b) = 1")
    (tmp_path / ".env.example").write_text("SNOWFLAKE_ACCOUNT=\nSNOWFLAKE_PASSWORD=\n")
    d = detect_stack.detect(tmp_path, 1000)
    assert d["warehouse"][0] == "snowflake"
    assert d["sql_dialect"][0] == "snowflake"
    assert "pandas" in d["python_stack"]
    assert "SNOWFLAKE_PASSWORD" in d["credentials_env_vars"]
    md = detect_stack.to_markdown(d)
    assert "SNOWFLAKE_PASSWORD (secret)" in md and "<!-- auto:start -->" in md


def test_dbt_profile_sets_warehouse(tmp_path):
    (tmp_path / "dbt_project.yml").write_text("name: x\n")
    (tmp_path / "profiles.yml").write_text("x:\n  outputs:\n    dev:\n      type: bigquery\n")
    d = detect_stack.detect(tmp_path, 1000)
    assert d["warehouse"][0] == "bigquery" and "dbt-core" in d["transformation"]


def test_local_files_only_suggests_duckdb(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "orders.csv").write_text("a,b\n1,2\n")
    d = detect_stack.detect(tmp_path, 1000)
    assert d["warehouse"][0].startswith("duckdb (local files")
    assert d["sql_dialect"] == ["duckdb"]


def test_empty_project_is_unknown(tmp_path):
    d = detect_stack.detect(tmp_path, 1000)
    assert d["warehouse"] == [] and "unknown" in detect_stack.to_markdown(d)
