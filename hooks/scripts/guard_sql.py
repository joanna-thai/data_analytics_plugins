#!/usr/bin/env python3
"""PreToolUse hook: require confirmation before destructive SQL / risky data commands.

Inspects Bash commands and the string arguments of MCP tool calls for:
  DROP, TRUNCATE, DELETE/UPDATE without WHERE, ALTER … DROP, GRANT/REVOKE,
  CREATE OR REPLACE TABLE/SCHEMA/DATABASE, INSERT OVERWRITE,
  `dbt run/build --full-refresh`, dbt against a prod target.
Returns permissionDecision "ask" (or "deny" when DA_SQL_READONLY=1).
Read-only SQL passes silently.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import disabled, emit, read_event, run  # noqa: E402

DESTRUCTIVE = [
    (r"\bdrop\s+(table|schema|database|view|materialized\s+view|warehouse|catalog|stage|function|procedure)\b", "DROP statement"),
    (r"\btruncate\s+(table\s+)?[\w.\"`\[\]]+", "TRUNCATE statement"),
    (r"\balter\s+table\s+[\w.\"`\[\]]+\s+drop\b", "ALTER TABLE … DROP"),
    (r"\b(grant|revoke)\s+[\w\s,]+\s+on\b", "GRANT/REVOKE (permission change)"),
    (r"\bcreate\s+or\s+replace\s+(transient\s+|temporary\s+|temp\s+)?(table|schema|database)\b", "CREATE OR REPLACE (overwrites existing object)"),
    (r"\binsert\s+overwrite\b", "INSERT OVERWRITE"),
]
DBT_RISK = [
    (r"\bdbt\s+(run|build|seed|snapshot)\b[^\n|;&]*--full-refresh\b", "dbt --full-refresh (rebuilds incremental models)"),
    (r"\bdbt\s+\w+\b[^\n|;&]*(--target|-t)\s+(prod|production|prd)\b", "dbt command against a production target"),
]
SQL_HINT = re.compile(r"\b(select|insert|update|delete|drop|truncate|alter|create|merge|grant|revoke)\b", re.I)


def strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def statements(text: str):
    for stmt in re.split(r";", text):
        stmt = stmt.strip()
        if stmt:
            yield stmt


def findings_for_sql(text: str) -> list[str]:
    found = []
    clean = strip_comments(text)
    low = clean.lower()
    for pat, label in DESTRUCTIVE:
        if re.search(pat, low):
            found.append(label)
    for stmt in statements(low):
        if re.search(r"\bdelete\s+from\b", stmt) and not re.search(r"\bwhere\b", stmt):
            found.append("DELETE without WHERE (deletes every row)")
        if re.search(r"\bupdate\s+[\w.\"`\[\]]+\s+set\b", stmt) and not re.search(r"\bwhere\b", stmt):
            found.append("UPDATE without WHERE (updates every row)")
    return found


def collect_strings(obj, out: list[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            collect_strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_strings(v, out)


def main() -> None:
    if disabled("guard_sql"):
        return
    event = read_event()
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    texts: list[str] = []
    if tool == "Bash":
        texts.append(str(tool_input.get("command", "")))
    elif tool.startswith("mcp__"):
        collect_strings(tool_input, texts)
    else:
        return

    findings: list[str] = []
    for text in texts:
        if tool == "Bash":
            for pat, label in DBT_RISK:
                if re.search(pat, text, re.I):
                    findings.append(label)
        if SQL_HINT.search(text):
            findings.extend(findings_for_sql(text))
    if not findings:
        return
    uniq = list(dict.fromkeys(findings))
    readonly = os.environ.get("DA_SQL_READONLY", "").lower() in ("1", "true", "yes")
    reason = ("data-analytics SQL guard (intentional check, not an error): potentially destructive "
              "data operation detected — "
              + "; ".join(uniq)
              + ". Confirm the target (dev vs prod), scope and backup/time-travel before proceeding.")
    if readonly:
        reason += " DA_SQL_READONLY=1 is set, so writes are blocked; run it yourself if intended."
    emit("PreToolUse", permissionDecision="deny" if readonly else "ask", permissionDecisionReason=reason)


if __name__ == "__main__":
    run(main)
