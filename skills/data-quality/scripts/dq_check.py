#!/usr/bin/env python3
"""Run declarative data-quality checks against a CSV/TSV/JSONL/Parquet file.

Config is JSON (stdlib) or YAML (needs PyYAML):

    {
      "dataset": "orders",
      "checks": [
        {"type": "row_count_min", "min": 1},
        {"type": "not_null", "column": "order_id"},
        {"type": "unique", "columns": ["order_id"]},
        {"type": "accepted_values", "column": "status", "values": ["placed", "shipped"]},
        {"type": "range", "column": "amount", "min": 0, "max": 100000},
        {"type": "regex", "column": "email", "pattern": "^[^@]+@[^@]+\\\\.[^@]+$"},
        {"type": "freshness", "column": "loaded_at", "max_age_hours": 24}
      ]
    }

Every check accepts optional "name", "severity" ("error" | "warn", default
"error") and, for column checks, "allow_null" (default true except not_null).
Null tokens: only the empty string by default ("NA" can be a real value, e.g. North
America). Add more with --null-tokens "NA,N/A,null" or a top-level "null_tokens" list
in the config.

Exit code: 0 all error-severity checks pass, 1 an error check failed, 2 usage error.

Usage:
    python3 dq_check.py data.csv --config checks.json
    python3 dq_check.py data.parquet --config checks.yml --format json
    python3 dq_check.py data.csv --config checks.json --now 2024-06-01T00:00:00Z
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

NULL_TOKENS = {""}
SAMPLE_FAILURES = 5


# --------------------------------------------------------------------------- io
def load_rows(path: Path, delimiter: str | None = None) -> tuple[list[str], list[dict]]:
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        with open(path, newline="", encoding="utf-8-sig") as fh:
            if delimiter is None:
                delimiter = "\t" if suffix == ".tsv" else ","
            reader = csv.DictReader(fh, delimiter=delimiter)
            rows = list(reader)
            return list(reader.fieldnames or []), rows
    if suffix in (".jsonl", ".ndjson"):
        rows = []
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
        cols: list[str] = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        return cols, rows
    if suffix in (".parquet", ".pq"):
        try:
            import duckdb  # type: ignore
            cur = duckdb.connect().execute("SELECT * FROM read_parquet(?)", [str(path)])
            cols = [d[0] for d in cur.description]
            return cols, [dict(zip(cols, r)) for r in cur.fetchall()]
        except ImportError:
            try:
                import pandas as pd  # type: ignore
            except ImportError:
                raise SystemExit("error: Parquet needs duckdb or pandas+pyarrow")
            df = pd.read_parquet(path)
            df = df.astype(object).where(df.notna(), None)
            return [str(c) for c in df.columns], df.to_dict("records")
    raise SystemExit(f"error: unsupported file type '{suffix}'")


def load_config(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yml", ".yaml"):
        try:
            import yaml  # type: ignore
        except ImportError:
            raise SystemExit("error: YAML config needs PyYAML (pip install pyyaml) — or use JSON")
        return yaml.safe_load(text)
    return json.loads(text)


# --------------------------------------------------------------------------- helpers
def is_null(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and v != v:
        return True
    return isinstance(v, str) and v.strip().lower() in NULL_TOKENS


def to_float(v):
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def to_datetime(v):
    if isinstance(v, datetime):
        dt = v
    else:
        s = str(v).strip().replace("Z", "+00:00")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            s += "T00:00:00"
        s = s.replace(" ", "T", 1)
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)  # naive timestamps assumed UTC
    return dt


def col_values(rows, column):
    return [r.get(column) for r in rows]


# --------------------------------------------------------------------------- checks
def check_row_count_min(rows, cfg, **_):
    n = len(rows)
    return n >= cfg["min"], f"{n:,} rows (min {cfg['min']:,})", []


def check_row_count_max(rows, cfg, **_):
    n = len(rows)
    return n <= cfg["max"], f"{n:,} rows (max {cfg['max']:,})", []


def check_not_null(rows, cfg, **_):
    vals = col_values(rows, cfg["column"])
    bad = [i for i, v in enumerate(vals) if is_null(v)]
    return not bad, f"{len(bad):,} nulls / {len(vals):,}", bad


def check_unique(rows, cfg, **_):
    cols = cfg.get("columns") or [cfg["column"]]
    keys = [tuple("" if is_null(r.get(c)) else str(r.get(c)) for c in cols) for r in rows]
    counts = Counter(keys)
    dup_keys = {k for k, c in counts.items() if c > 1}
    bad = [i for i, k in enumerate(keys) if k in dup_keys]
    return not dup_keys, f"{len(dup_keys):,} duplicated keys ({len(bad):,} rows)", bad


def check_accepted_values(rows, cfg, **_):
    allowed = {str(v) for v in cfg["values"]}
    allow_null = cfg.get("allow_null", True)
    bad = []
    for i, v in enumerate(col_values(rows, cfg["column"])):
        if is_null(v):
            if not allow_null:
                bad.append(i)
        elif str(v).strip() not in allowed:
            bad.append(i)
    return not bad, f"{len(bad):,} rows outside {sorted(allowed)}", bad


def check_range(rows, cfg, **_):
    lo, hi = cfg.get("min"), cfg.get("max")
    allow_null = cfg.get("allow_null", True)
    bad = []
    for i, v in enumerate(col_values(rows, cfg["column"])):
        if is_null(v):
            if not allow_null:
                bad.append(i)
            continue
        x = to_float(v)
        if x is None or (lo is not None and x < lo) or (hi is not None and x > hi):
            bad.append(i)
    return not bad, f"{len(bad):,} rows outside [{lo}, {hi}] or non-numeric", bad


def check_regex(rows, cfg, **_):
    rx = re.compile(cfg["pattern"])
    allow_null = cfg.get("allow_null", True)
    bad = []
    for i, v in enumerate(col_values(rows, cfg["column"])):
        if is_null(v):
            if not allow_null:
                bad.append(i)
        elif not rx.fullmatch(str(v).strip()):
            bad.append(i)
    return not bad, f"{len(bad):,} rows not matching /{cfg['pattern']}/", bad


def check_freshness(rows, cfg, now: datetime, **_):
    parsed = [to_datetime(v) for v in col_values(rows, cfg["column"]) if not is_null(v)]
    parsed = [d for d in parsed if d is not None]
    if not parsed:
        return False, "no parsable timestamps", []
    latest = max(parsed)
    age_h = (now - latest).total_seconds() / 3600
    return age_h <= cfg["max_age_hours"], \
        f"latest {latest.isoformat()} is {age_h:,.1f}h old (max {cfg['max_age_hours']}h)", []


def check_expression_not_future(rows, cfg, now: datetime, **_):
    bad = []
    for i, v in enumerate(col_values(rows, cfg["column"])):
        d = None if is_null(v) else to_datetime(v)
        if d is not None and d > now:
            bad.append(i)
    return not bad, f"{len(bad):,} timestamps in the future", bad


CHECKS = {
    "row_count_min": check_row_count_min,
    "row_count_max": check_row_count_max,
    "not_null": check_not_null,
    "unique": check_unique,
    "accepted_values": check_accepted_values,
    "range": check_range,
    "regex": check_regex,
    "freshness": check_freshness,
    "not_in_future": check_expression_not_future,
}


def run_checks(columns, rows, config, now=None):
    now = now or datetime.now(timezone.utc)
    results = []
    for idx, cfg in enumerate(config.get("checks", []), 1):
        ctype = cfg.get("type")
        name = cfg.get("name") or f"{ctype}" + (f"({cfg.get('column') or ','.join(cfg.get('columns', []))})"
                                                 if cfg.get("column") or cfg.get("columns") else "")
        severity = cfg.get("severity", "error")
        fn = CHECKS.get(ctype)
        if fn is None:
            results.append({"name": name, "type": ctype, "severity": severity, "status": "error",
                            "detail": f"unknown check type; valid: {sorted(CHECKS)}", "sample_rows": []})
            continue
        needed = cfg.get("columns") or ([cfg["column"]] if "column" in cfg else [])
        missing = [c for c in needed if c not in columns]
        if missing:
            results.append({"name": name, "type": ctype, "severity": severity, "status": "fail",
                            "detail": f"column(s) not found: {missing}", "sample_rows": []})
            continue
        try:
            ok, detail, bad = fn(rows, cfg, now=now)
        except KeyError as e:
            ok, detail, bad = False, f"config missing key {e}", []
        status = "pass" if ok else ("warn" if severity == "warn" else "fail")
        # data-row numbers are 1-based; +1 more for the CSV header line
        results.append({"name": name, "type": ctype, "severity": severity, "status": status,
                        "detail": detail, "sample_rows": [i + 1 for i in bad[:SAMPLE_FAILURES]]})
    return results


def render_markdown(dataset, results) -> str:
    icon = {"pass": "✅ pass", "warn": "⚠️ warn", "fail": "❌ fail", "error": "❌ config"}
    lines = [f"# Data quality: {dataset}", "",
             "| # | check | severity | status | detail | sample failing rows |",
             "|---|---|---|---|---|---|"]
    for i, r in enumerate(results, 1):
        lines.append(f"| {i} | `{r['name']}` | {r['severity']} | {icon[r['status']]} | {r['detail']} | "
                     f"{', '.join(map(str, r['sample_rows']))} |")
    n_fail = sum(r["status"] in ("fail", "error") for r in results)
    n_warn = sum(r["status"] == "warn" for r in results)
    lines += ["", f"**{len(results) - n_fail - n_warn} passed, {n_warn} warnings, {n_fail} failed.**"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="data file (csv, tsv, jsonl, parquet)")
    ap.add_argument("--config", required=True, help="checks config (.json, or .yml with PyYAML)")
    ap.add_argument("--format", choices=["markdown", "json"], default="markdown")
    ap.add_argument("--delimiter", help="force delimiter for text files")
    ap.add_argument("--null-tokens", default="",
                    help='extra text values to treat as null, comma-separated (e.g. "NA,N/A,null")')
    ap.add_argument("--now", help="ISO timestamp to use as 'now' for freshness (default: current UTC)")
    args = ap.parse_args(argv)

    path, cfg_path = Path(args.path), Path(args.config)
    for p in (path, cfg_path):
        if not p.is_file():
            print(f"error: file not found: {p}", file=sys.stderr)
            return 2
    config = load_config(cfg_path)
    extra = [t for t in args.null_tokens.split(",") if t.strip()] + list(config.get("null_tokens", []))
    NULL_TOKENS.clear()
    NULL_TOKENS.update({""} | {str(t).strip().lower() for t in extra})
    columns, rows = load_rows(path, args.delimiter)
    now = to_datetime(args.now) if args.now else None
    results = run_checks(columns, rows, config, now=now)
    dataset = config.get("dataset", path.name)
    if args.format == "json":
        print(json.dumps({"dataset": dataset, "rows": len(rows), "results": results}, indent=2))
    else:
        sys.stdout.write(render_markdown(dataset, results))
    return 1 if any(r["status"] in ("fail", "error") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
