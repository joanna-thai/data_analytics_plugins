#!/usr/bin/env python3
"""Test a warehouse/database connection with `SELECT 1` – without printing secrets.

Reads configuration from environment variables (see --list), lazily imports
only the connector it needs, runs a trivial query, and prints a diagnostic.
Secret values (passwords, tokens, keys) are never printed; any that appear in
error messages are redacted.

Examples:
  test_connection.py --list                      # engines + env vars they read
  test_connection.py --check-only                # env vars + packages, no network
  test_connection.py --engine snowflake
  test_connection.py                              # auto-detect engine from env vars
  test_connection.py --engine postgres --format json

Exit codes: 0 success, 1 connection/query failed, 2 configuration problem.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time
from typing import Callable

SECRET_MARKERS = ("PASSWORD", "SECRET", "TOKEN", "PASSPHRASE", "PRIVATE_KEY", "CREDENTIALS", "PWD")


ENGINES: dict[str, dict] = {
    "snowflake": {
        "module": "snowflake.connector", "pip": "snowflake-connector-python",
        "required": ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER"],
        "optional": ["SNOWFLAKE_AUTHENTICATOR", "SNOWFLAKE_PASSWORD", "SNOWFLAKE_PRIVATE_KEY_PATH",
                     "SNOWFLAKE_PRIVATE_KEY_PASSPHRASE", "SNOWFLAKE_ROLE", "SNOWFLAKE_WAREHOUSE",
                     "SNOWFLAKE_DATABASE", "SNOWFLAKE_SCHEMA"],
    },
    "databricks": {
        "module": "databricks.sql", "pip": "databricks-sql-connector",
        "required": ["DATABRICKS_HOST", "DATABRICKS_HTTP_PATH"],
        "optional": ["DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID", "DATABRICKS_CLIENT_SECRET"],
    },
    "bigquery": {
        "module": "google.cloud.bigquery", "pip": "google-cloud-bigquery",
        "required": ["GOOGLE_CLOUD_PROJECT"],
        "optional": ["BIGQUERY_LOCATION", "GOOGLE_APPLICATION_CREDENTIALS"],
    },
    "redshift": {
        "module": "redshift_connector", "pip": "redshift_connector",
        "required": ["REDSHIFT_DATABASE"],
        "optional": ["REDSHIFT_HOST", "REDSHIFT_PORT", "REDSHIFT_USER", "REDSHIFT_PASSWORD",
                     "REDSHIFT_CLUSTER_ID", "REDSHIFT_WORKGROUP", "AWS_PROFILE", "AWS_REGION"],
    },
    "postgres": {
        "module": "psycopg", "alt_modules": ["psycopg2"], "pip": "psycopg[binary]",
        "required": ["PGHOST"],
        "optional": ["PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD", "PGSSLMODE"],
    },
    "mssql": {
        "module": "pyodbc", "pip": "pyodbc (+ Microsoft ODBC Driver 18; azure-identity for token auth)",
        "required": ["MSSQL_SERVER", "MSSQL_DATABASE"],
        "optional": ["MSSQL_DRIVER", "MSSQL_AUTH", "MSSQL_USER", "MSSQL_PASSWORD",
                     "AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET"],
    },
    "duckdb": {
        "module": "duckdb", "pip": "duckdb",
        "required": [],
        "optional": ["DUCKDB_PATH", "MOTHERDUCK_TOKEN"],
    },
    "clickhouse": {
        "module": "clickhouse_connect", "pip": "clickhouse-connect",
        "required": ["CLICKHOUSE_HOST"],
        "optional": ["CLICKHOUSE_PORT", "CLICKHOUSE_USER", "CLICKHOUSE_PASSWORD",
                     "CLICKHOUSE_DATABASE", "CLICKHOUSE_SECURE"],
    },
    "sqlalchemy": {
        "module": "sqlalchemy", "pip": "sqlalchemy (+ the dialect's driver)",
        "required": ["DATABASE_URL"],
        "optional": [],
    },
}

# auto-detect order: most specific first, generic last
AUTO_ORDER = ["snowflake", "databricks", "bigquery", "redshift", "mssql", "clickhouse",
              "postgres", "sqlalchemy", "duckdb"]


def is_secret_name(name: str) -> bool:
    return any(m in name.upper() for m in SECRET_MARKERS) or name.upper() == "DATABASE_URL"


def secret_values(env: dict[str, str]) -> list[str]:
    vals = [v for k, v in env.items() if v and len(v) >= 4 and is_secret_name(k)]
    url = env.get("DATABASE_URL", "")
    m = re.match(r"^[\w+]+://[^:/@]+:([^@]+)@", url)
    if m:
        vals.append(m.group(1))
    return sorted(set(vals), key=len, reverse=True)


def redact(text: str, env: dict[str, str]) -> str:
    for v in secret_values(env):
        text = text.replace(v, "***")
    # generic URL password redaction
    return re.sub(r"(://[^:/@\s]+:)[^@\s]+@", r"\1***@", text)


def module_available(spec: dict) -> str | None:
    for mod in [spec["module"], *spec.get("alt_modules", [])]:
        try:
            if importlib.util.find_spec(mod) is not None:
                return mod
        except (ImportError, ValueError):
            continue
    return None


def env_status(engine: str, env: dict[str, str]) -> dict:
    spec = ENGINES[engine]
    status = {}
    for name in spec["required"] + spec["optional"]:
        val = env.get(name)
        status[name] = ("set (secret)" if is_secret_name(name) else "set") if val else "missing"
    missing = [n for n in spec["required"] if not env.get(n)]
    return {"engine": engine, "vars": status, "missing_required": missing,
            "package": module_available(spec), "pip": spec["pip"]}


def detect_engine(env: dict[str, str]) -> str | None:
    for engine in AUTO_ORDER:
        req = ENGINES[engine]["required"]
        if req and all(env.get(n) for n in req):
            return engine
    if env.get("DUCKDB_PATH") or env.get("MOTHERDUCK_TOKEN"):
        return "duckdb"
    return None


# --------------------------------------------------------------------------- runners
# Each runner returns (result_of_select_1, extra_info_dict). Imports are lazy.

def run_snowflake(env):
    import snowflake.connector
    kw = dict(account=env["SNOWFLAKE_ACCOUNT"], user=env["SNOWFLAKE_USER"],
              login_timeout=30, session_parameters={"QUERY_TAG": "connection-test"})
    for key, var in [("role", "SNOWFLAKE_ROLE"), ("warehouse", "SNOWFLAKE_WAREHOUSE"),
                     ("database", "SNOWFLAKE_DATABASE"), ("schema", "SNOWFLAKE_SCHEMA")]:
        if env.get(var):
            kw[key] = env[var]
    if env.get("SNOWFLAKE_PRIVATE_KEY_PATH"):
        kw["authenticator"] = "SNOWFLAKE_JWT"
        kw["private_key_file"] = os.path.expanduser(env["SNOWFLAKE_PRIVATE_KEY_PATH"])
        if env.get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"):
            kw["private_key_file_pwd"] = env["SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"]
    elif env.get("SNOWFLAKE_PASSWORD"):
        kw["password"] = env["SNOWFLAKE_PASSWORD"]
        if env.get("SNOWFLAKE_AUTHENTICATOR"):
            kw["authenticator"] = env["SNOWFLAKE_AUTHENTICATOR"]
    else:
        kw["authenticator"] = env.get("SNOWFLAKE_AUTHENTICATOR", "externalbrowser")
    with snowflake.connector.connect(**kw) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1, CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_VERSION()")
        one, role, wh, ver = cur.fetchone()
        return one, {"role": role, "warehouse": wh, "server_version": ver}


def run_databricks(env):
    from databricks import sql
    kw = {"server_hostname": re.sub(r"^https?://", "", env["DATABRICKS_HOST"]).rstrip("/"),
          "http_path": env["DATABRICKS_HTTP_PATH"]}
    if env.get("DATABRICKS_TOKEN"):
        kw["access_token"] = env["DATABRICKS_TOKEN"]
    else:
        kw["auth_type"] = "databricks-oauth"
    with sql.connect(**kw) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1, current_user(), current_catalog()")
        one, user, catalog = cur.fetchone()
        return one, {"user": user, "catalog": catalog}


def run_bigquery(env):
    from google.cloud import bigquery
    client = bigquery.Client(project=env["GOOGLE_CLOUD_PROJECT"], location=env.get("BIGQUERY_LOCATION"))
    cfg = bigquery.QueryJobConfig(labels={"purpose": "connection-test"}, maximum_bytes_billed=10**7)
    row = list(client.query("SELECT 1 AS one, SESSION_USER() AS user", job_config=cfg).result())[0]
    return row["one"], {"user": row["user"], "project": client.project}


def run_redshift(env):
    import redshift_connector
    if env.get("REDSHIFT_PASSWORD"):
        kw = dict(host=env.get("REDSHIFT_HOST"), port=int(env.get("REDSHIFT_PORT", 5439)),
                  database=env["REDSHIFT_DATABASE"], user=env.get("REDSHIFT_USER"),
                  password=env["REDSHIFT_PASSWORD"])
    else:
        kw = dict(iam=True, database=env["REDSHIFT_DATABASE"], db_user=env.get("REDSHIFT_USER"),
                  profile=env.get("AWS_PROFILE"), region=env.get("AWS_REGION"))
        if env.get("REDSHIFT_WORKGROUP"):
            kw.update(is_serverless=True, serverless_work_group=env["REDSHIFT_WORKGROUP"])
        else:
            kw.update(cluster_identifier=env.get("REDSHIFT_CLUSTER_ID"))
        if env.get("REDSHIFT_HOST"):
            kw["host"] = env["REDSHIFT_HOST"]
    conn = redshift_connector.connect(**{k: v for k, v in kw.items() if v is not None})
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1, current_user, version()")
        one, user, ver = cur.fetchone()
        return one, {"user": user, "server_version": ver[:60]}
    finally:
        conn.close()


def run_postgres(env):
    try:
        import psycopg
        conn = psycopg.connect("", connect_timeout=15)
    except ImportError:
        import psycopg2 as psycopg  # type: ignore
        conn = psycopg.connect("", connect_timeout=15)
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1, current_user, current_database(), current_setting('server_version')")
        one, user, db, ver = cur.fetchone()
        return one, {"user": user, "database": db, "server_version": ver}
    finally:
        conn.close()


def run_mssql(env):
    import pyodbc
    driver = env.get("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
    base = (f"Driver={{{driver}}};Server=tcp:{env['MSSQL_SERVER']},1433;"
            f"Database={env['MSSQL_DATABASE']};Encrypt=yes;TrustServerCertificate=no;APP=connection-test")
    auth = env.get("MSSQL_AUTH", "token")
    attrs = {}
    if auth == "token":
        import struct
        from azure.identity import DefaultAzureCredential
        tok = DefaultAzureCredential().get_token("https://database.windows.net/.default").token.encode("utf-16-le")
        attrs = {1256: struct.pack(f"<I{len(tok)}s", len(tok), tok)}
        conn_str = base
    elif auth == "SqlPassword":
        conn_str = f"{base};UID={env.get('MSSQL_USER', '')};PWD={env.get('MSSQL_PASSWORD', '')}"
    else:
        conn_str = f"{base};Authentication={auth}"
        if env.get("MSSQL_USER"):
            conn_str += f";UID={env['MSSQL_USER']}"
        if env.get("MSSQL_PASSWORD"):
            conn_str += f";PWD={env['MSSQL_PASSWORD']}"
    conn = pyodbc.connect(conn_str, attrs_before=attrs or None, timeout=30)
    try:
        row = conn.cursor().execute("SELECT 1, SUSER_SNAME(), @@VERSION").fetchone()
        return row[0], {"user": row[1], "server_version": str(row[2]).splitlines()[0]}
    finally:
        conn.close()


def run_duckdb(env):
    import duckdb
    path = env.get("DUCKDB_PATH", ":memory:")
    read_only = path not in (":memory:",) and not path.startswith("md:") and os.path.exists(path)
    con = duckdb.connect(path, read_only=read_only)
    try:
        one, ver = con.execute("SELECT 1, version()").fetchone()
        return one, {"database": path, "server_version": ver}
    finally:
        con.close()


def run_clickhouse(env):
    import clickhouse_connect
    client = clickhouse_connect.get_client(
        host=env["CLICKHOUSE_HOST"], port=int(env.get("CLICKHOUSE_PORT", 8443)),
        username=env.get("CLICKHOUSE_USER", "default"), password=env.get("CLICKHOUSE_PASSWORD", ""),
        database=env.get("CLICKHOUSE_DATABASE", "default"),
        secure=env.get("CLICKHOUSE_SECURE", "true").lower() == "true")
    one, user, ver = client.query("SELECT 1, currentUser(), version()").result_rows[0]
    return one, {"user": user, "server_version": ver}


def run_sqlalchemy(env):
    import sqlalchemy as sa
    engine = sa.create_engine(env["DATABASE_URL"], pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            one = conn.execute(sa.text("SELECT 1")).scalar()
            return one, {"dialect": engine.dialect.name}
    finally:
        engine.dispose()


RUNNERS: dict[str, Callable] = {
    "snowflake": run_snowflake, "databricks": run_databricks, "bigquery": run_bigquery,
    "redshift": run_redshift, "postgres": run_postgres, "mssql": run_mssql,
    "duckdb": run_duckdb, "clickhouse": run_clickhouse, "sqlalchemy": run_sqlalchemy,
}

HINTS = [
    (r"externalbrowser|browser", "SSO needs an interactive browser; for headless use key-pair/OAuth client credentials."),
    (r"(?i)certificate verify failed|SSL", "TLS issue: set REQUESTS_CA_BUNDLE/SSL_CERT_FILE to your corporate CA bundle; don't disable verification."),
    (r"(?i)timed? ?out|timeout", "Network path blocked or compute starting: check VPN/firewall/IP allow-list, or warehouse state."),
    (r"(?i)password authentication failed|incorrect username or password|Login failed|invalid access token|401", "Credentials rejected: check user, secret expiry, and that env vars are exported in this shell."),
    (r"(?i)not authorized|permission denied|access denied|403", "Authenticated but missing grants/roles: see the engine reference for least-privilege roles."),
    (r"(?i)could not resolve|name or service not known|nodename nor servname", "Hostname wrong: check account/host format in the engine reference."),
    (r"(?i)data source name not found|can't open lib", "ODBC driver missing: install 'ODBC Driver 18 for SQL Server' and check `odbcinst -q -d`."),
]


def hint_for(msg: str) -> str | None:
    for pattern, hint in HINTS:
        if re.search(pattern, msg):
            return hint
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=["auto", *ENGINES], default="auto")
    ap.add_argument("--check-only", action="store_true", help="report env vars + packages; no connection")
    ap.add_argument("--list", action="store_true", help="list engines and the env vars each reads")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    args = ap.parse_args(argv)
    env = dict(os.environ)

    def out(obj: dict, text: str) -> None:
        print(json.dumps(obj, indent=2, default=str) if args.format == "json" else text)

    if args.list:
        lines = []
        for name, spec in ENGINES.items():
            lines.append(f"{name:11s} pip: {spec['pip']}\n  required: {', '.join(spec['required']) or '-'}"
                         f"\n  optional: {', '.join(spec['optional']) or '-'}")
        out({k: {kk: v[kk] for kk in ('required', 'optional', 'pip')} for k, v in ENGINES.items()},
            "\n".join(lines))
        return 0

    engine = detect_engine(env) if args.engine == "auto" else args.engine

    if args.check_only:
        engines = [engine] if engine else list(ENGINES)
        reports = [env_status(e, env) for e in engines]
        text = []
        for r in reports:
            ready = not r["missing_required"] and r["package"]
            text.append(f"[{'READY' if ready else 'NOT READY'}] {r['engine']}  package: "
                        f"{r['package'] or 'missing → pip install ' + r['pip']}")
            for k, v in r["vars"].items():
                text.append(f"    {k:36s} {v}")
        out({"engine_detected": engine, "reports": reports}, "\n".join(text))
        return 0 if engine and not reports[0]["missing_required"] and reports[0]["package"] else 2

    if not engine:
        msg = "No engine detected from environment variables. Use --engine or --list to see what to set."
        out({"ok": False, "error": msg}, msg)
        return 2

    status = env_status(engine, env)
    if status["missing_required"]:
        msg = f"{engine}: missing required env vars: {', '.join(status['missing_required'])}"
        out({"ok": False, "engine": engine, "error": msg}, msg)
        return 2
    if not status["package"]:
        msg = f"{engine}: connector not installed → pip install {ENGINES[engine]['pip']}"
        out({"ok": False, "engine": engine, "error": msg}, msg)
        return 2

    t0 = time.perf_counter()
    try:
        one, info = RUNNERS[engine](env)
    except Exception as exc:  # noqa: BLE001 - report any driver error
        msg = redact(f"{type(exc).__name__}: {exc}", env)
        hint = hint_for(msg)
        out({"ok": False, "engine": engine, "error": msg, "hint": hint},
            f"FAILED {engine}: {msg}" + (f"\nHint: {hint}" if hint else ""))
        return 1
    elapsed = time.perf_counter() - t0
    info = {k: redact(str(v), env) for k, v in info.items()}
    ok = str(one) == "1"
    out({"ok": ok, "engine": engine, "elapsed_s": round(elapsed, 2), **info},
        f"{'OK' if ok else 'UNEXPECTED RESULT'} {engine} in {elapsed:.2f}s  "
        + "  ".join(f"{k}={v}" for k, v in info.items()))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
