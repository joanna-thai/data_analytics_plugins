"""Tests for skills/sql-analysis/scripts/sql_check.py (stdlib regex mode)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "sql-analysis" / "scripts" / "sql_check.py"
spec = importlib.util.spec_from_file_location("sql_check", SCRIPT)
sql_check = importlib.util.module_from_spec(spec)
sys.modules["sql_check"] = sql_check  # needed for @dataclass
spec.loader.exec_module(sql_check)


def rules(sql, partitions=None):
    return {f.rule for f in sql_check.regex_checks(sql, partitions or {})}


def test_clean_query_has_no_findings():
    sql = """
    WITH o AS (
      SELECT order_id, customer_id, amount FROM orders
      WHERE order_ts >= '2024-01-01' AND order_ts < '2024-02-01'
    )
    SELECT c.region, SUM(o.amount) AS revenue
    FROM o LEFT JOIN customers c ON c.customer_id = o.customer_id
    GROUP BY c.region
    """
    assert rules(sql) == set()


def test_select_star_flagged_but_not_exclude():
    assert "select-star" in rules("SELECT * FROM t")
    assert "select-star" not in rules("SELECT * EXCLUDE (pii) FROM t")
    assert "select-star" not in rules("SELECT COUNT(*) FROM t")


def test_comments_and_strings_are_ignored():
    sql = "-- SELECT * FROM x\nSELECT a FROM t WHERE note = 'SELECT * FROM y' /* DELETE FROM t */"
    assert rules(sql) == set()


def test_cartesian_joins():
    assert "cartesian-join" in rules("SELECT a FROM t1, t2 WHERE t1.id = t2.id")
    assert "cartesian-join" in rules("SELECT a FROM t1 JOIN t2 WHERE t1.x = 1")
    assert "cartesian-join" not in rules("SELECT a FROM t1 CROSS JOIN t2")
    assert "cartesian-join" not in rules("SELECT a FROM t1 JOIN t2 USING (id)")


def test_join_on_derived_table_not_flagged():
    sql = "SELECT a FROM e LEFT JOIN (SELECT id FROM u WHERE x = 1) u ON u.id = e.uid"
    assert "cartesian-join" not in rules(sql)


def test_not_in_between_avg_ratio():
    r = rules("SELECT AVG(clicks / views) FROM t WHERE id NOT IN (SELECT id FROM u) "
              "AND created_at BETWEEN '2024-01-01' AND '2024-02-01'")
    assert {"not-in-subquery", "between-timestamp", "avg-of-ratio"} <= r


def test_destructive_statements():
    assert "destructive" in rules("DELETE FROM t")
    assert "destructive" in rules("DROP TABLE t")
    assert "destructive" not in rules("DELETE FROM t WHERE id = 1")


def test_missing_partition_filter():
    p = {"events": "event_date"}
    assert "missing-partition" in rules("SELECT user_id FROM analytics.events", p)
    assert "missing-partition" not in rules(
        "SELECT user_id FROM analytics.events WHERE event_date >= '2024-01-01'", p)


def test_line_numbers():
    findings = sql_check.regex_checks("SELECT a FROM t\n\nSELECT * FROM u", {})
    assert [f.line for f in findings if f.rule == "select-star"] == [3]


def test_cli_json_and_exit_codes(tmp_path, capsys):
    q = tmp_path / "q.sql"
    q.write_text("SELECT * FROM t")
    assert sql_check.main([str(q), "--format", "json"]) == 0  # warning < error threshold
    out = json.loads(capsys.readouterr().out)
    assert out["findings"][0]["rule"] == "select-star"
    assert sql_check.main([str(q), "--fail-on", "warning"]) == 1
    q.write_text("DELETE FROM t")
    assert sql_check.main([str(q)]) == 1


def test_transpile_requires_or_uses_sqlglot(tmp_path, capsys):
    q = tmp_path / "q.sql"
    q.write_text("SELECT IFF(a > 0, 1, 0) AS f FROM t")
    try:
        import sqlglot  # noqa: F401
    except ImportError:
        with pytest.raises(SystemExit):
            sql_check.main([str(q), "--dialect", "snowflake", "--transpile", "bigquery"])
        return
    assert sql_check.main([str(q), "--dialect", "snowflake", "--transpile", "bigquery"]) == 0
    assert "IF(" in capsys.readouterr().out.upper()
