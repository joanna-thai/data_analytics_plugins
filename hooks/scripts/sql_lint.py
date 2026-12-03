#!/usr/bin/env python3
"""PostToolUse hook: lint .sql files after they are written or edited.

* Uses sqlfluff when installed (respects a project .sqlfluff config; otherwise
  passes the dialect from DATA_CONTEXT.md).
* Always runs a few cheap correctness heuristics that sqlfluff does not cover.
Feedback is returned as additionalContext; never blocks.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import context_value, disabled, emit, find_data_context, project_root, read_event, run  # noqa: E402

DIALECTS = {"snowflake": "snowflake", "bigquery": "bigquery", "databricks": "databricks",
            "spark": "sparksql", "redshift": "redshift", "postgres": "postgres", "tsql": "tsql",
            "sqlserver": "tsql", "fabric": "tsql", "duckdb": "duckdb", "mysql": "mysql",
            "clickhouse": "clickhouse", "trino": "trino", "ansi": "ansi"}

HEURISTICS = [
    (r"\bnot\s+in\s*\(\s*select\b", "NOT IN (subquery) returns no rows if the subquery yields a NULL — prefer NOT EXISTS."),
    (r"\bbetween\b[^\n]*\b(timestamp|_at\b|datetime)", "BETWEEN on timestamps is inclusive at both ends — prefer >= start AND < end."),
    (r"(?<![\w.])count\s*\(\s*distinct\s+[^)]*\|\|", "COUNT(DISTINCT a || b) can collide — use a delimiter or a tuple/hash."),
    (r"\bunion\b(?!\s+all)", "UNION de-duplicates rows (costly, may hide duplicates) — use UNION ALL unless dedup is intended."),
]


def shared_rule_findings(text: str) -> list[str] | None:
    """Run the sql-analysis skill's rule set (sql_check.py) so the hook and the skill agree.

    Returns None when the skill isn't next to the hooks (e.g. hooks vendored on their own).
    """
    script = Path(__file__).resolve().parents[2] / "skills" / "sql-analysis" / "scripts" / "sql_check.py"
    if not script.is_file():
        return None
    import importlib.util

    spec = importlib.util.spec_from_file_location("da_sql_check", script)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["da_sql_check"] = mod
    spec.loader.exec_module(mod)
    findings = mod.regex_checks(text, {})
    return [f"L{f.line} {f.rule} ({f.severity}): {f.message}" for f in mod.dedupe(findings)]


def find_sqlfluff_config(path: Path, root: Path) -> bool:
    cur = path.parent.resolve()
    root = root.resolve()
    for _ in range(10):
        if any((cur / n).exists() for n in (".sqlfluff", "setup.cfg", "tox.ini", "pyproject.toml")) and \
                ((cur / ".sqlfluff").exists() or "sqlfluff" in _safe_read(cur / "pyproject.toml")):
            return True
        if cur == root or cur.parent == cur:
            break
        cur = cur.parent
    return False


def _safe_read(p: Path) -> str:
    try:
        return p.read_text(errors="ignore")
    except OSError:
        return ""


def main() -> None:
    if disabled("sql_lint"):
        return
    event = read_event()
    tool_input = event.get("tool_input") or {}
    path = Path(str(tool_input.get("file_path") or ""))
    if path.suffix.lower() != ".sql" or not path.is_file():
        return
    root = project_root(event)
    text = _safe_read(path)
    notes: list[str] = []
    shared = shared_rule_findings(text)
    if shared is not None:
        notes.extend(shared)
        # sql_check covers NOT IN / BETWEEN; keep only the heuristics it doesn't have
        extra = HEURISTICS[2:]
    else:
        extra = HEURISTICS
    low = re.sub(r"--[^\n]*", "", text.lower())
    for pat, msg in extra:
        if re.search(pat, low):
            notes.append(msg)

    exe = shutil.which("sqlfluff")
    if exe:
        cmd = [exe, "lint", str(path), "--format", "json", "--nocolor", "--disable-progress-bar"]
        if not find_sqlfluff_config(path, root):
            ctx = find_data_context(root)
            dialect = context_value(_safe_read(ctx), "sql_dialect") if ctx else None
            cmd += ["--dialect", DIALECTS.get((dialect or "ansi").lower(), "ansi")]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=25, cwd=str(root))
            data = json.loads(proc.stdout or "[]")
            violations = []
            jinja = "{{" in text or "{%" in text
            for file_res in data:
                for v in file_res.get("violations", []):
                    code = v.get("code", "")
                    if jinja and code.startswith(("TMP", "PRS")):
                        continue
                    line = v.get("start_line_no", v.get("line_no", "?"))
                    violations.append(f"L{line} {code}: {v.get('description', '')}")
            if violations:
                notes.append(f"sqlfluff found {len(violations)} issue(s); first ones:\n  " + "\n  ".join(violations[:10])
                             + "\n  (auto-fix: `sqlfluff fix <file>`)")
        except (subprocess.SubprocessError, ValueError, OSError):
            pass

    if notes:
        emit("PostToolUse", additionalContext=f"SQL review for {path.name}:\n- " + "\n- ".join(notes))


if __name__ == "__main__":
    run(main)
