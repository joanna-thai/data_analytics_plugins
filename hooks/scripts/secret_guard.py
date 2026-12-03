#!/usr/bin/env python3
"""PreToolUse hook: stop credentials from being hard-coded into files.

Blocks Write/Edit/MultiEdit/NotebookEdit when the new content contains private
keys, cloud/warehouse tokens, inline passwords or connection strings with
embedded passwords. Local `.env` files (not `.env.example`) are allowed.
Disable with DA_HOOKS_DISABLE=secret_guard.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import disabled, emit, read_event, run  # noqa: E402

PATTERNS = [
    (r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----", "private key"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS access key id"),
    (r"\bdapi[0-9a-f]{32}\b", "Databricks personal access token"),
    (r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", "GitHub token"),
    (r"\bxox[abprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"\bsk-[A-Za-z0-9_-]{32,}\b", "API secret key"),
    (r"\bAIza[0-9A-Za-z_-]{35}\b", "Google API key"),
    (r"\"private_key\"\s*:\s*\"-----BEGIN", "GCP service-account key"),
    (r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
     r"\s*[:=]\s*[\"']([^\"'\s]{6,})[\"']", "inline password/secret"),
    (r"(?i)\b(?:postgres(?:ql)?|mysql|mssql|redshift|snowflake|databricks|jdbc:[a-z]+|mongodb(?:\+srv)?)://"
     r"[^:/\s@]+:([^@\s/]{4,})@", "connection string with embedded password"),
]
PLACEHOLDER = re.compile(
    r"(?i)^(\$\{?[A-Z_]+\}?|<[^>]+>|\*+|x{3,}|your[_-]?\w*|changeme|change_me|password|secret|example\w*|"
    r"dummy\w*|placeholder|redacted|\{\{.*\}\}|%\(.*\)s|os\.environ.*|env\(.*\))$"
)
ALLOWED_FILES = re.compile(r"(^|/)\.env(\.[\w-]+)?$")
TEMPLATE_FILES = re.compile(r"(^|/)\.env\.(example|sample|template|dist)$", re.I)


def new_content(tool_input: dict) -> str:
    parts = []
    for key in ("content", "new_string", "new_source"):
        if isinstance(tool_input.get(key), str):
            parts.append(tool_input[key])
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict) and isinstance(edit.get("new_string"), str):
            parts.append(edit["new_string"])
    return "\n".join(parts)


def scan(text: str) -> list[str]:
    hits = []
    for pat, label in PATTERNS:
        for m in re.finditer(pat, text):
            captured = m.group(1) if m.groups() else None
            if captured is not None and PLACEHOLDER.match(captured.strip()):
                continue
            hits.append(label)
            break
    return hits


def main() -> None:
    if disabled("secret_guard"):
        return
    event = read_event()
    tool_input = event.get("tool_input") or {}
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    if ALLOWED_FILES.search(path) and not TEMPLATE_FILES.search(path):
        return
    hits = scan(new_content(tool_input))
    if not hits:
        return
    emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=(
        f"BLOCKED on purpose by the data-analytics secret guard (not a crash): the content for "
        f"{path or 'this file'} appears to contain "
        f"{', '.join(dict.fromkeys(hits))}. Do not hard-code credentials: read them from environment "
        "variables (os.environ[...] / ${VAR}), a git-ignored .env, a secrets manager, or the "
        "warehouse's SSO/key-pair auth. If this is a false positive, use an obvious placeholder "
        "or set DA_HOOKS_DISABLE=secret_guard."))


if __name__ == "__main__":
    run(main)
