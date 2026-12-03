#!/usr/bin/env python3
"""SessionStart hook: inject the project's DATA_CONTEXT.md (trimmed) into the session.

If no DATA_CONTEXT.md exists but the project looks like a data project, add a
one-line hint to run /da-setup. Prints nothing for non-data projects.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import disabled, emit, find_data_context, project_root, read_event, run  # noqa: E402

MAX_CHARS = 6000
DATA_MARKERS = ("dbt_project.yml", "profiles.yml", "requirements.txt", "pyproject.toml",
                "environment.yml", "notebooks", "sql", "models", "analysis", "analyses")
DATA_SUFFIXES = (".sql", ".ipynb", ".pbip", ".pbix", ".twb", ".twbx", ".lkml", ".parquet", ".csv")


def looks_like_data_project(root) -> bool:
    try:
        names = os.listdir(root)
    except OSError:
        return False
    if any(n in DATA_MARKERS for n in names) and any(
        n.endswith(DATA_SUFFIXES) or n in ("dbt_project.yml", "notebooks", "sql", "models") for n in names
    ):
        return True
    return sum(1 for n in names if n.endswith(DATA_SUFFIXES)) >= 2


def main() -> None:
    if disabled("session_context"):
        return
    event = read_event()
    root = project_root(event)
    ctx = find_data_context(root)
    if ctx:
        text = ctx.read_text(errors="ignore")
        if len(text) > MAX_CHARS:
            text = text[:MAX_CHARS] + "\n…(truncated — read DATA_CONTEXT.md for the rest)"
        emit("SessionStart", additionalContext=(
            "Project data context (from DATA_CONTEXT.md — follow its dialect, tools, metric "
            "definitions and sensitive-data rules):\n\n" + text))
    elif looks_like_data_project(root):
        emit("SessionStart", additionalContext=(
            "This looks like a data project but has no DATA_CONTEXT.md. Before non-trivial "
            "analysis, suggest running /da-setup (data-project-context skill) to record the "
            "warehouse, SQL dialect, BI tool and metric definitions."))


if __name__ == "__main__":
    run(main)
