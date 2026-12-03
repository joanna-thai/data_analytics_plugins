"""Tests for hooks/scripts — run each hook as a subprocess with a JSON event on stdin."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "hooks" / "scripts"


def run_hook(name, event, env=None, cwd=None):
    import os
    e = dict(os.environ)
    e.pop("DA_HOOKS_DISABLE", None)
    e.pop("DA_SQL_READONLY", None)
    e.update(env or {})
    proc = subprocess.run([sys.executable, str(SCRIPTS / name)], input=json.dumps(event),
                          capture_output=True, text=True, env=e, cwd=cwd, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


@pytest.mark.parametrize("cmd", [
    'snowsql -q "DELETE FROM sales.orders"',
    'psql -c "drop table analytics.users"',
    'bq query "TRUNCATE TABLE ds.t"',
    'psql -c "update customers set email = null"',
    'databricks sql "CREATE OR REPLACE TABLE main.x AS SELECT 1"',
    "dbt build --select orders --full-refresh",
    "dbt run -t prod",
])
def test_guard_sql_asks_on_destructive(cmd):
    out = run_hook("guard_sql.py", bash(cmd))
    assert out and out["permissionDecision"] == "ask"


@pytest.mark.parametrize("cmd", [
    'snowsql -q "select * from orders where order_date >= \'2024-01-01\'"',
    'psql -c "delete from tmp where id = 3"',
    "ls -la",
    "dbt build --select orders",
    "python3 -c \"print('update notes')\"",
])
def test_guard_sql_allows_safe(cmd):
    assert run_hook("guard_sql.py", bash(cmd)) is None


def test_guard_sql_ignores_comments():
    assert run_hook("guard_sql.py", bash('psql -c "-- drop table x\nselect 1"')) is None


def test_guard_sql_mcp_and_readonly_mode():
    event = {"tool_name": "mcp__snowflake__run_query", "tool_input": {"statement": "DROP SCHEMA raw"}}
    assert run_hook("guard_sql.py", event)["permissionDecision"] == "ask"
    out = run_hook("guard_sql.py", event, env={"DA_SQL_READONLY": "1"})
    assert out["permissionDecision"] == "deny"


def test_hooks_can_be_disabled():
    assert run_hook("guard_sql.py", bash('psql -c "drop table t"'), env={"DA_HOOKS_DISABLE": "guard_sql"}) is None
    assert run_hook("guard_sql.py", bash('psql -c "drop table t"'), env={"DA_HOOKS_DISABLE": "1"}) is None


def write(path, content):
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": content}}


@pytest.mark.parametrize("content", [
    'conn = snowflake.connector.connect(user="me", password="S3cretPass!")',
    "-----BEGIN RSA PRIVATE KEY-----\nMIIE...",
    "url = 'postgresql://analyst:hunter2pw@db.internal:5432/prod'",
    "token = 'dapi" + "0123456789abcdef" * 2 + "'",
    "AWS_ACCESS_KEY_ID = AKIA" + "ABCDEFGHIJKLMNOP",
])
def test_secret_guard_denies(content):
    out = run_hook("secret_guard.py", write("etl/load.py", content))
    assert out and out["permissionDecision"] == "deny"


@pytest.mark.parametrize("content", [
    'conn = connect(password=os.environ["SNOWFLAKE_PASSWORD"])',
    'password = "<your-password>"',
    "url = 'postgresql://${PGUSER}:${PGPASSWORD}@host/db'",
    'api_key: "${API_KEY}"',
    "select * from users where password_reset_at is not null",
])
def test_secret_guard_allows(content):
    assert run_hook("secret_guard.py", write("etl/load.py", content)) is None


def test_secret_guard_allows_local_env_but_not_example():
    assert run_hook("secret_guard.py", write(".env", 'PASSWORD="realpass123"')) is None
    assert run_hook("secret_guard.py", write(".env.example", 'PASSWORD="realpass123"'))["permissionDecision"] == "deny"


def test_secret_guard_multiedit():
    event = {"tool_name": "MultiEdit", "tool_input": {"file_path": "a.py", "edits": [
        {"old_string": "x", "new_string": 'secret = "abcdef123456"'}]}}
    assert run_hook("secret_guard.py", event)["permissionDecision"] == "deny"


def test_session_context_injects_data_context(tmp_path):
    (tmp_path / "DATA_CONTEXT.md").write_text("# Data context\n- `sql_dialect`: bigquery\n")
    out = run_hook("session_context.py", {"cwd": str(tmp_path), "source": "startup"})
    assert "bigquery" in out["additionalContext"]


def test_session_context_hint_for_data_project(tmp_path):
    (tmp_path / "dbt_project.yml").write_text("name: x\n")
    (tmp_path / "models").mkdir()
    out = run_hook("session_context.py", {"cwd": str(tmp_path)})
    assert "/da-setup" in out["additionalContext"]


def test_session_context_silent_elsewhere(tmp_path):
    (tmp_path / "index.js").write_text("console.log(1)")
    assert run_hook("session_context.py", {"cwd": str(tmp_path)}) is None


@pytest.mark.parametrize("prompt,expect", [
    ("Why did conversion drop last week?", "metric-investigation"),
    ("what sample size do I need for this experiment", "ab-testing"),
    ("write a DAX measure for YoY growth", "powerbi"),
    ("make a chart of revenue by region", "data-visualization"),
])
def test_prompt_router(prompt, expect):
    out = run_hook("prompt_router.py", {"prompt": prompt})
    assert expect in out["additionalContext"]


def test_prompt_router_silent():
    assert run_hook("prompt_router.py", {"prompt": "rename this variable"}) is None
    assert run_hook("prompt_router.py", {"prompt": "/explore-data foo"}) is None


def test_sql_lint_heuristics(tmp_path):
    f = tmp_path / "q.sql"
    f.write_text("select a from t where id not in (select id from u)\nunion\nselect a from v")
    out = run_hook("sql_lint.py", {"cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": str(f)}},
                   env={"PATH": "/usr/bin:/bin"})
    assert "NOT EXISTS" in out["additionalContext"] and "UNION ALL" in out["additionalContext"]


def test_sql_lint_ignores_non_sql(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1")
    assert run_hook("sql_lint.py", {"tool_input": {"file_path": str(f)}}) is None


def test_hooks_fail_open_on_garbage():
    for name in ("guard_sql.py", "secret_guard.py", "session_context.py", "prompt_router.py", "sql_lint.py"):
        proc = subprocess.run([sys.executable, str(SCRIPTS / name)], input="not json",
                              capture_output=True, text=True, timeout=30)
        assert proc.returncode == 0


def test_hooks_json_references_existing_scripts():
    data = json.loads((ROOT / "hooks" / "hooks.json").read_text())
    for groups in data["hooks"].values():
        for group in groups:
            for h in group["hooks"]:
                script = h["command"].split("/hooks/scripts/")[1].split('"')[0]
                assert (SCRIPTS / script).is_file(), script


def test_sql_lint_uses_skill_rules(tmp_path):
    f = tmp_path / "q.sql"
    f.write_text("select * from orders o, customers c where o.id = c.id")
    out = run_hook("sql_lint.py", {"tool_input": {"file_path": str(f)}}, env={"PATH": "/usr/bin:/bin"})
    assert "select-star" in out["additionalContext"] and "cartesian-join" in out["additionalContext"]


def test_sql_lint_falls_back_when_hooks_vendored_alone(tmp_path):
    import shutil
    vendored = tmp_path / "a" / "b" / "hooks"
    shutil.copytree(SCRIPTS, vendored)
    f = tmp_path / "q.sql"
    f.write_text("select a from t where id not in (select id from u)")
    proc = subprocess.run([sys.executable, str(vendored / "sql_lint.py")],
                          input=json.dumps({"tool_input": {"file_path": str(f)}}),
                          capture_output=True, text=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert "NOT EXISTS" in json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
