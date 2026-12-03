"""Tests for skills/warehouse-connections/scripts/test_connection.py (no network)."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[1] / "skills" / "warehouse-connections"
          / "scripts" / "test_connection.py")
spec = importlib.util.spec_from_file_location("test_connection_script", SCRIPT)
tc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tc)

ALL_VARS = {v for s in tc.ENGINES.values() for v in s["required"] + s["optional"]}


@pytest.fixture
def clean_env(monkeypatch):
    for v in ALL_VARS | {"DATABASE_URL"}:
        monkeypatch.delenv(v, raising=False)
    return monkeypatch


def test_every_engine_has_a_runner():
    assert set(tc.ENGINES) == set(tc.RUNNERS)
    assert set(tc.AUTO_ORDER) == set(tc.ENGINES)


def test_detect_engine():
    assert tc.detect_engine({}) is None
    assert tc.detect_engine({"SNOWFLAKE_ACCOUNT": "a", "SNOWFLAKE_USER": "u"}) == "snowflake"
    assert tc.detect_engine({"PGHOST": "h"}) == "postgres"
    assert tc.detect_engine({"DUCKDB_PATH": "x.duckdb"}) == "duckdb"
    # incomplete config is not detected
    assert tc.detect_engine({"SNOWFLAKE_ACCOUNT": "a"}) is None


def test_redaction():
    env = {"SNOWFLAKE_PASSWORD": "hunter2-secret", "PGHOST": "db.example.com",
           "DATABASE_URL": "postgresql://bob:p%40ss@host/db"}
    msg = "auth failed for hunter2-secret at db.example.com using postgresql://bob:p%40ss@host/db"
    red = tc.redact(msg, env)
    assert "hunter2-secret" not in red and "p%40ss" not in red
    assert "db.example.com" in red  # non-secret values are kept


def test_env_status_never_contains_values():
    env = {"PGHOST": "db.example.com", "PGPASSWORD": "topsecret"}
    status = tc.env_status("postgres", env)
    blob = json.dumps(status)
    assert "topsecret" not in blob and "db.example.com" not in blob
    assert status["vars"]["PGPASSWORD"] == "set (secret)"
    assert status["missing_required"] == []


def test_missing_required_returns_2(clean_env, capsys):
    clean_env.setenv("SNOWFLAKE_PASSWORD", "x" * 10)
    assert tc.main(["--engine", "snowflake"]) == 2
    assert "SNOWFLAKE_ACCOUNT" in capsys.readouterr().out


def test_no_engine_returns_2(clean_env):
    assert tc.main([]) == 2


def test_list_and_check_only(clean_env, capsys):
    assert tc.main(["--list", "--format", "json"]) == 0
    listing = json.loads(capsys.readouterr().out)
    assert "snowflake" in listing and "required" in listing["snowflake"]
    clean_env.setenv("PGHOST", "localhost")
    clean_env.setenv("PGPASSWORD", "supersecret")
    tc.main(["--check-only"])
    assert "supersecret" not in capsys.readouterr().out


def test_duckdb_in_memory(clean_env, capsys):
    pytest.importorskip("duckdb")
    assert tc.main(["--engine", "duckdb", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_driver_error_is_redacted(clean_env, capsys):
    clean_env.setenv("PGHOST", "localhost")
    clean_env.setenv("PGPASSWORD", "very-secret-pw")

    def boom(env):
        raise RuntimeError("password authentication failed for very-secret-pw")

    clean_env.setitem(tc.RUNNERS, "postgres", boom)
    clean_env.setattr(tc, "module_available", lambda spec: "psycopg")
    assert tc.main(["--engine", "postgres"]) == 1
    out = capsys.readouterr().out
    assert "very-secret-pw" not in out and "***" in out and "Hint:" in out
