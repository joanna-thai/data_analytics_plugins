"""Shared helpers for data-analytics hooks. Standard library only.

Hooks receive a JSON event on stdin and may print a JSON response on stdout.
Every hook must *fail open*: any unexpected error results in no output and exit 0.
Set DA_HOOKS_DISABLE=1 to turn all hooks off, or DA_HOOKS_DISABLE=guard_sql,sql_lint
to disable individual ones.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def disabled(name: str) -> bool:
    val = os.environ.get("DA_HOOKS_DISABLE", "").strip().lower()
    if not val:
        return False
    if val in ("1", "true", "all", "yes"):
        return True
    return name.lower() in {v.strip() for v in val.split(",")}


def read_event() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except (ValueError, OSError):
        return {}


def emit(event_name: str, **fields) -> None:
    out = {"hookSpecificOutput": {"hookEventName": event_name, **fields}}
    sys.stdout.write(json.dumps(out))


def project_root(event: dict) -> Path:
    for key in ("cwd",):
        if event.get(key):
            return Path(event[key])
    for env in ("CLAUDE_PROJECT_DIR", "PWD"):
        if os.environ.get(env):
            return Path(os.environ[env])
    return Path.cwd()


def find_data_context(start: Path) -> Path | None:
    """Look for DATA_CONTEXT.md in start and its parents (stop at filesystem root or .git)."""
    cur = start.resolve()
    for _ in range(8):
        cand = cur / "DATA_CONTEXT.md"
        if cand.is_file():
            return cand
        if (cur / ".git").exists() or cur.parent == cur:
            break
        cur = cur.parent
    return None


def context_value(text: str, key: str) -> str | None:
    """Extract `key`: value from a DATA_CONTEXT.md bullet like "- `sql_dialect`: snowflake"."""
    import re

    m = re.search(rf"`{re.escape(key)}`\s*:\s*([^\n]+)", text)
    if not m:
        return None
    val = m.group(1).strip()
    val = val.split("(inferred)")[0].split("|")[0].strip().strip("<>").strip()
    return val or None


def run(main) -> None:
    try:
        main()
    except Exception:  # noqa: BLE001 - hooks must never break the agent session
        pass
    sys.exit(0)
