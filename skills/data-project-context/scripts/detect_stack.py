#!/usr/bin/env python3
"""Detect a data project's tech stack without reading secret values.

Scans dependency manifests, dbt / BI project files, SQL files and config
filenames under --root and prints a draft DATA_CONTEXT tech-stack block
(markdown) or JSON.

Usage:
    python3 detect_stack.py --root . [--format markdown|json] [--max-files 5000]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".tox",
    "target", "dbt_packages", ".mypy_cache", ".pytest_cache", "dist", "build",
    ".ipynb_checkpoints", "site-packages",
}

# python package -> (category, value)
PY_SIGNALS = {
    "snowflake-connector-python": ("warehouse", "snowflake"),
    "snowflake-snowpark-python": ("warehouse", "snowflake"),
    "databricks-sql-connector": ("warehouse", "databricks"),
    "databricks-connect": ("warehouse", "databricks"),
    "databricks-sdk": ("warehouse", "databricks"),
    "google-cloud-bigquery": ("warehouse", "bigquery"),
    "pandas-gbq": ("warehouse", "bigquery"),
    "redshift-connector": ("warehouse", "redshift"),
    "psycopg2": ("warehouse", "postgres"),
    "psycopg2-binary": ("warehouse", "postgres"),
    "psycopg": ("warehouse", "postgres"),
    "pyodbc": ("warehouse", "sqlserver"),
    "pymssql": ("warehouse", "sqlserver"),
    "duckdb": ("warehouse", "duckdb"),
    "pymysql": ("warehouse", "mysql"),
    "clickhouse-connect": ("warehouse", "clickhouse"),
    "pandas": ("python_stack", "pandas"),
    "polars": ("python_stack", "polars"),
    "pyspark": ("python_stack", "pyspark"),
    "dbt-core": ("transformation", "dbt-core"),
    "sqlmesh": ("transformation", "sqlmesh"),
    "apache-airflow": ("orchestration", "airflow"),
    "dagster": ("orchestration", "dagster"),
    "prefect": ("orchestration", "prefect"),
    "streamlit": ("bi_tool", "streamlit"),
    "dash": ("bi_tool", "dash"),
    "matplotlib": ("viz_libs", "matplotlib"),
    "seaborn": ("viz_libs", "seaborn"),
    "plotly": ("viz_libs", "plotly"),
    "altair": ("viz_libs", "altair"),
    "openpyxl": ("bi_tool", "excel"),
    "xlsxwriter": ("bi_tool", "excel"),
    "scikit-learn": ("ml", "scikit-learn"),
    "xgboost": ("ml", "xgboost"),
    "lightgbm": ("ml", "lightgbm"),
    "statsmodels": ("ml", "statsmodels"),
    "mlflow": ("ml", "mlflow"),
    "great-expectations": ("data_quality", "great-expectations"),
    "pandera": ("data_quality", "pandera"),
    "soda-core": ("data_quality", "soda"),
    "jupyter": ("notebooks", "jupyter"),
    "jupyterlab": ("notebooks", "jupyter"),
    "notebook": ("notebooks", "jupyter"),
}
for _adapter in ("snowflake", "databricks", "bigquery", "redshift", "postgres",
                 "sqlserver", "fabric", "duckdb", "spark", "trino", "synapse"):
    PY_SIGNALS[f"dbt-{_adapter}"] = ("warehouse", {"spark": "databricks",
                                                   "synapse": "sqlserver"}.get(_adapter, _adapter))

FILE_SIGNALS = [
    (re.compile(r"(^|/)dbt_project\.yml$"), "transformation", "dbt-core"),
    (re.compile(r"\.pbix$|\.pbip$|\.pbit$|(^|/)definition\.pbism$|\.tmdl$"), "bi_tool", "powerbi"),
    (re.compile(r"\.twbx?$|\.tds$"), "bi_tool", "tableau"),
    (re.compile(r"\.lkml$"), "bi_tool", "looker"),
    (re.compile(r"\.xlsx$|\.xlsm$"), "bi_tool", "excel"),
    (re.compile(r"\.ipynb$"), "notebooks", "jupyter"),
    (re.compile(r"(^|/)databricks\.yml$|(^|/)\.databricks/"), "warehouse", "databricks"),
    (re.compile(r"(^|/)snowflake\.yml$|(^|/)\.snowflake/"), "warehouse", "snowflake"),
    (re.compile(r"(^|/)dags/.*\.py$"), "orchestration", "airflow"),
]

SQL_DIALECT_HINTS = {
    "snowflake": [r"\bQUALIFY\b", r"\bFLATTEN\s*\(", r"::VARIANT", r"\bIFF\s*\(", r"\bTRY_TO_\w+\("],
    "bigquery": [r"`[\w-]+\.[\w-]+\.[\w-]+`", r"\bSAFE_CAST\b", r"\bUNNEST\s*\(", r"\bSTRUCT\s*<", r"_TABLE_SUFFIX"],
    "databricks": [r"\bUSING\s+DELTA\b", r"\bOPTIMIZE\s+\w+", r"\bZORDER\b", r"\bexplode\s*\(", r"\bLATERAL\s+VIEW\b"],
    "tsql": [r"\bTOP\s*\(?\d+", r"\bNVARCHAR\b", r"\bGETDATE\s*\(", r"\[\w+\]\.\[\w+\]", r"\bISNULL\s*\("],
    "postgres": [r"::\w+", r"\bILIKE\b", r"\bDISTINCT\s+ON\b", r"\bGENERATE_SERIES\b", r"\bJSONB\b"],
    "redshift": [r"\bDISTKEY\b", r"\bSORTKEY\b", r"\bGETDATE\s*\(\)", r"\bLISTAGG\b"],
    "duckdb": [r"\bread_parquet\s*\(", r"\bread_csv(_auto)?\s*\(", r"\bEXCLUDE\s*\(", r"\bPIVOT\b"],
}

ENV_VAR_RE = re.compile(
    r"\b((?:SNOWFLAKE|DATABRICKS|BIGQUERY|GOOGLE|GCP|REDSHIFT|PG|POSTGRES|MSSQL|AZURE|"
    r"FABRIC|DBT|MOTHERDUCK|AWS)_[A-Z0-9_]+)\b"
)
SECRET_WORDS = ("PASSWORD", "SECRET", "TOKEN", "KEY", "PRIVATE")
LOCAL_DATA_SUFFIXES = (".csv", ".tsv", ".parquet", ".jsonl", ".ndjson", ".duckdb", ".db", ".sqlite")


def iter_files(root: Path, max_files: int):
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".venv")]
        for name in filenames:
            yield Path(dirpath) / name
            count += 1
            if count >= max_files:
                return


def parse_requirements(text: str) -> set[str]:
    pkgs = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = re.match(r"([A-Za-z0-9_.\-]+)", line)
        if m:
            pkgs.add(m.group(1).lower().replace("_", "-"))
    return pkgs


def parse_pyproject(text: str) -> set[str]:
    pkgs = set()
    for m in re.finditer(r"""["']([A-Za-z0-9_.\-]+)\s*(?:\[[^\]]*\])?\s*(?:[<>=!~;].*?)?["']""", text):
        pkgs.add(m.group(1).lower().replace("_", "-"))
    # poetry style: name = "^1.0"
    for m in re.finditer(r"^\s*([A-Za-z0-9_.\-]+)\s*=\s*[\"'{]", text, re.M):
        pkgs.add(m.group(1).lower().replace("_", "-"))
    return pkgs


def detect(root: Path, max_files: int) -> dict:
    found: dict[str, Counter] = {}
    env_vars: set[str] = set()
    dialect_scores: Counter = Counter()
    sql_files = 0
    local_data_files = 0

    def add(cat: str, val: str, weight: int = 1):
        found.setdefault(cat, Counter())[val] += weight

    for path in iter_files(root, max_files):
        rel = path.relative_to(root).as_posix()
        name = path.name.lower()
        if name.endswith(LOCAL_DATA_SUFFIXES):
            local_data_files += 1
        for rx, cat, val in FILE_SIGNALS:
            if rx.search(rel):
                add(cat, val)
        try:
            if name.startswith("requirements") and name.endswith((".txt", ".in")):
                pkgs = parse_requirements(path.read_text(errors="ignore"))
            elif name in ("pyproject.toml", "pipfile", "setup.cfg"):
                pkgs = parse_pyproject(path.read_text(errors="ignore"))
            elif name in ("environment.yml", "environment.yaml", "conda.yml"):
                pkgs = parse_requirements(re.sub(r"^\s*-\s*", "", path.read_text(errors="ignore"), flags=re.M))
            else:
                pkgs = set()
            for p in pkgs:
                if p in PY_SIGNALS:
                    cat, val = PY_SIGNALS[p]
                    add(cat, val, 3)
            if name == "profiles.yml" or (name.endswith((".yml", ".yaml")) and "dbt" in rel):
                text = path.read_text(errors="ignore")
                for m in re.finditer(r"^\s*type:\s*([a-z_]+)", text, re.M):
                    add("warehouse", {"spark": "databricks"}.get(m.group(1), m.group(1)), 5)
            if name.endswith(".sql") and sql_files < 400:
                sql_files += 1
                text = path.read_text(errors="ignore")[:50_000]
                for dialect, patterns in SQL_DIALECT_HINTS.items():
                    for pat in patterns:
                        if re.search(pat, text, re.I):
                            dialect_scores[dialect] += 1
            if name in (".env.example", ".env.sample", ".env.template", "docker-compose.yml",
                        "profiles.yml", "databricks.yml") or name.endswith((".py", ".toml", ".yml", ".yaml")):
                if path.stat().st_size < 500_000:
                    for m in ENV_VAR_RE.finditer(path.read_text(errors="ignore")):
                        env_vars.add(m.group(1))
        except (OSError, UnicodeDecodeError):
            continue

    def top(cat: str, n: int = 3) -> list[str]:
        return [v for v, _ in found.get(cat, Counter()).most_common(n)]

    warehouse = top("warehouse", 3)
    if not warehouse and local_data_files:
        # Only local files and no warehouse signals: DuckDB queries CSV/Parquet/JSON in place.
        warehouse = [f"duckdb (local files: {local_data_files} found)"]
    dialect_map = {"sqlserver": "tsql", "fabric": "tsql", "mysql": "mysql", "clickhouse": "clickhouse"}
    dialect = [d for d, _ in dialect_scores.most_common(2)]
    if not dialect and warehouse:
        first = warehouse[0].split(" ", 1)[0]
        dialect = [dialect_map.get(first, first)]

    return {
        "warehouse": warehouse,
        "sql_dialect": dialect,
        "python_stack": top("python_stack"),
        "notebooks": top("notebooks", 1),
        "transformation": top("transformation", 2),
        "bi_tool": top("bi_tool", 3),
        "viz_libs": top("viz_libs", 4),
        "orchestration": top("orchestration", 2),
        "ml": top("ml", 4),
        "data_quality": top("data_quality", 3),
        "credentials_env_vars": sorted(env_vars)[:30],
        "credentials_note": "names only; values never read" if env_vars else "",
        "sql_files_scanned": sql_files,
        "local_data_files": local_data_files,
    }


def to_markdown(d: dict) -> str:
    def fmt(v):
        if isinstance(v, list):
            return " | ".join(v) + " (inferred)" if v else "unknown — ask the user"
        return str(v)

    lines = ["<!-- auto:start -->"]
    for key in ("warehouse", "sql_dialect", "python_stack", "notebooks", "transformation",
                "bi_tool", "viz_libs", "orchestration", "ml", "data_quality"):
        lines.append(f"- `{key}`: {fmt(d[key])}")
    envs = [e for e in d["credentials_env_vars"]]
    flagged = [e + (" (secret)" if any(w in e for w in SECRET_WORDS) else "") for e in envs]
    lines.append(f"- `credentials_env_vars`: {', '.join(flagged) if flagged else 'none found'}")
    lines.append("<!-- auto:end -->")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="project root to scan")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--max-files", type=int, default=5000)
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    result = detect(root, args.max_files)
    print(json.dumps(result, indent=2) if args.format == "json" else to_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
