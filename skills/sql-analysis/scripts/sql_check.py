#!/usr/bin/env python3
"""Static checks for analytical SQL, with optional dialect transpilation.

Works with the standard library (regex heuristics). If `sqlglot` is installed
(`pip install sqlglot`) it also parses the SQL to report syntax errors and can
transpile between dialects.

Checks:
  select-star          SELECT * in a query (cost, brittle schemas)
  cartesian-join       comma join / JOIN without ON or USING (fan-out risk)
  not-in-subquery      NOT IN (SELECT ...) returns nothing if the subquery has NULLs
  between-timestamp    BETWEEN on a timestamp-like column (double counts boundary)
  missing-partition    table listed via --partition TABLE:COLUMN queried without filtering COLUMN
  destructive          DELETE/UPDATE without WHERE, DROP, TRUNCATE
  avg-of-ratio         AVG(a / b) – usually should be SUM(a) / SUM(b)
  syntax               parse error (sqlglot only)

Usage:
  sql_check.py query.sql [--dialect snowflake] [--partition events:event_date]
  sql_check.py query.sql --dialect snowflake --transpile bigquery
  echo "select * from t" | sql_check.py - --format json
Exit codes: 0 ok, 1 findings at/above --fail-on level, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass

SEVERITY_ORDER = {"info": 0, "warning": 1, "error": 2}
DIALECTS = ["snowflake", "bigquery", "databricks", "spark", "redshift", "postgres",
            "tsql", "duckdb", "mysql", "trino", "clickhouse"]


@dataclass
class Finding:
    rule: str
    severity: str
    line: int
    message: str


def strip_comments_and_strings(sql: str) -> str:
    """Blank out comments and string literals, preserving offsets/newlines."""
    out = []
    i, n = 0, len(sql)
    while i < n:
        c = sql[i]
        if sql.startswith("--", i):
            j = sql.find("\n", i)
            j = n if j == -1 else j
            out.append(" " * (j - i))
            i = j
        elif sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            j = n if j == -1 else j + 2
            out.append(re.sub(r"[^\n]", " ", sql[i:j]))
            i = j
        elif c == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'" and j + 1 < n and sql[j + 1] == "'":
                    j += 2
                    continue
                if sql[j] == "'":
                    break
                j += 1
            j = min(j + 1, n)
            out.append("'" + re.sub(r"[^\n]", " ", sql[i + 1:j - 1]) + ("'" if j - i > 1 else ""))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def regex_checks(sql: str, partitions: dict[str, str]) -> list[Finding]:
    s = strip_comments_and_strings(sql)
    findings: list[Finding] = []

    for m in re.finditer(r"\bSELECT\s+(?:DISTINCT\s+|TOP\s*\(?\d+\)?\s+)?\*(?!\s*(?:EXCLUDE|EXCEPT)\b)", s, re.I):
        findings.append(Finding("select-star", "warning", line_of(s, m.start()),
                                "SELECT * – list the columns you need (cost, schema drift)."))

    # comma joins: FROM a, b   (but not inside function calls)
    for m in re.finditer(r"\bFROM\s+[\w.\"`\[\]]+(?:\s+(?:AS\s+)?\w+)?\s*,\s*(?!\s*(?:LATERAL|TABLE|UNNEST)\b)[\w.\"`\[\]]+", s, re.I):
        findings.append(Finding("cartesian-join", "warning", line_of(s, m.start()),
                                "Comma join – use explicit JOIN ... ON to avoid accidental cartesian products."))

    # JOIN without ON/USING before next JOIN/WHERE/GROUP/ORDER/end
    join_re = re.compile(r"\b((?:LEFT|RIGHT|FULL|INNER)\s+(?:OUTER\s+)?JOIN|(?<!CROSS )(?<!LATERAL )JOIN)\b", re.I)
    for m in join_re.finditer(s):
        tail = s[m.end():]
        stripped = tail.lstrip()
        if stripped.startswith("("):  # derived table: skip balanced parens
            depth, k = 0, len(tail) - len(stripped)
            for k in range(k, len(tail)):
                depth += {"(": 1, ")": -1}.get(tail[k], 0)
                if depth == 0:
                    break
            tail = tail[k + 1:]
        stop = re.search(r"\b(JOIN|WHERE|GROUP\s+BY|ORDER\s+BY|QUALIFY|HAVING|UNION|LIMIT|WINDOW)\b|\)|;|$", tail, re.I)
        segment = tail[: stop.start()] if stop else tail
        if not re.search(r"\b(ON|USING)\b", segment, re.I) and not re.search(r"\b(LATERAL|UNNEST|FLATTEN)\b", segment, re.I):
            findings.append(Finding("cartesian-join", "error", line_of(s, m.start()),
                                    "JOIN without ON/USING – this is a cartesian product."))

    for m in re.finditer(r"\bNOT\s+IN\s*\(\s*SELECT\b", s, re.I):
        findings.append(Finding("not-in-subquery", "warning", line_of(s, m.start()),
                                "NOT IN (SELECT …) returns no rows if the subquery yields a NULL – use NOT EXISTS."))

    for m in re.finditer(r"\b([\w.]*(?:_at|_ts|_time|timestamp|datetime))\s+BETWEEN\b", s, re.I):
        findings.append(Finding("between-timestamp", "warning", line_of(s, m.start()),
                                f"BETWEEN on timestamp '{m.group(1)}' – use half-open ts >= start AND ts < end."))

    for m in re.finditer(r"\bAVG\s*\(\s*[\w.]+\s*/\s*[\w.]+", s, re.I):
        findings.append(Finding("avg-of-ratio", "info", line_of(s, m.start()),
                                "AVG(a / b) is an unweighted mean of ratios – usually SUM(a) / NULLIF(SUM(b), 0)."))

    for stmt_m in re.finditer(r"[^;]+", s):
        stmt = stmt_m.group(0)
        if re.match(r"\s*(DELETE\s+FROM|UPDATE)\b", stmt, re.I) and not re.search(r"\bWHERE\b", stmt, re.I):
            findings.append(Finding("destructive", "error", line_of(s, stmt_m.start() + len(stmt) - len(stmt.lstrip())),
                                    "DELETE/UPDATE without WHERE affects every row."))
        mm = re.match(r"\s*(DROP|TRUNCATE)\b", stmt, re.I)
        if mm:
            findings.append(Finding("destructive", "error", line_of(s, stmt_m.start() + len(stmt) - len(stmt.lstrip())),
                                    f"{mm.group(1).upper()} statement – destructive; confirm with the user first."))

    for table, col in partitions.items():
        tname = re.escape(table.split(".")[-1])
        for m in re.finditer(rf"\b(?:FROM|JOIN)\s+[\w.\"`]*\b{tname}\b", s, re.I):
            if not re.search(rf"\b{re.escape(col)}\b", s[m.end():], re.I):
                findings.append(Finding("missing-partition", "error", line_of(s, m.start()),
                                        f"'{table}' read without filtering partition column '{col}'."))
    return findings


def sqlglot_checks(sql: str, dialect: str | None) -> tuple[list[Finding], bool]:
    """Syntax validation via sqlglot (if installed). Returns (findings, used_sqlglot)."""
    try:
        import sqlglot
        from sqlglot.errors import ParseError
    except ImportError:
        return [], False
    try:
        sqlglot.parse(sql, read=dialect)
    except ParseError as e:
        errs = getattr(e, "errors", []) or [{}]
        line = errs[0].get("line", 1) if isinstance(errs[0], dict) else 1
        return [Finding("syntax", "error", line or 1, f"Parse error: {str(e).splitlines()[0]}")], True
    return [], True


def transpile(sql: str, read: str | None, write: str) -> str:
    try:
        import sqlglot
    except ImportError:
        raise SystemExit("--transpile needs sqlglot: pip install sqlglot")
    return ";\n\n".join(sqlglot.transpile(sql, read=read, write=write, pretty=True)) + ";"


def dedupe(findings: list[Finding]) -> list[Finding]:
    seen, out = set(), []
    for f in sorted(findings, key=lambda f: (f.line, f.rule)):
        key = (f.rule, f.line)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="SQL file, or - for stdin")
    ap.add_argument("--dialect", choices=DIALECTS, help="source dialect (for sqlglot parsing)")
    ap.add_argument("--partition", action="append", default=[], metavar="TABLE:COLUMN",
                    help="require a filter on COLUMN whenever TABLE is read (repeatable)")
    ap.add_argument("--transpile", choices=DIALECTS, metavar="DIALECT", help="print SQL converted to DIALECT")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--fail-on", choices=["info", "warning", "error", "never"], default="error")
    args = ap.parse_args(argv)

    try:
        sql = sys.stdin.read() if args.path == "-" else open(args.path, encoding="utf-8").read()
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if args.transpile:
        print(transpile(sql, args.dialect, args.transpile))
        return 0

    partitions = {}
    for p in args.partition:
        if ":" not in p:
            print(f"error: --partition expects TABLE:COLUMN, got {p!r}", file=sys.stderr)
            return 2
        t, c = p.split(":", 1)
        partitions[t] = c

    findings = regex_checks(sql, partitions)
    ast_findings, used_sqlglot = sqlglot_checks(sql, args.dialect)
    findings = dedupe(findings + ast_findings)

    if args.format == "json":
        print(json.dumps({"engine": "sqlglot+regex" if used_sqlglot else "regex",
                          "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        if not findings:
            print("OK – no issues found" + ("" if used_sqlglot else " (regex mode; pip install sqlglot for parsing)"))
        for f in findings:
            print(f"line {f.line}: [{f.severity}] {f.rule}: {f.message}")

    if args.fail_on == "never":
        return 0
    threshold = SEVERITY_ORDER[args.fail_on]
    return 1 if any(SEVERITY_ORDER[f.severity] >= threshold for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
