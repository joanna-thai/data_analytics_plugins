"""Minimal YAML-frontmatter reader/writer (stdlib only).

Supports the subset used in this repo: `key: value`, quoted strings, folded
(`>-`, `>`) and literal (`|`, `|-`) block scalars, and simple nested maps one
level deep (e.g. `metadata:` followed by indented `k: v`). That is enough for
SKILL.md, command and agent files; PyYAML is used instead when installed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.S)


def split(text: str) -> tuple[str, str]:
    m = FM_RE.match(text)
    if not m:
        raise ValueError("missing YAML frontmatter (file must start with ---)")
    return m.group(1), m.group(2)


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        return inner.replace("\\\"", "\"") if v[0] == '"' else inner.replace("''", "'")
    return v


def parse(fm: str) -> dict:
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(fm)
        return data if isinstance(data, dict) else {}
    except ImportError:
        pass
    data: dict = {}
    lines = fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).rstrip()
        if val in (">", ">-", "|", "|-", ">+", "|+"):
            block = []
            i += 1
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            if val.startswith(">"):
                text = " ".join(b for b in block if b)
            else:
                text = "\n".join(block).strip("\n")
            data[key] = text
            continue
        if val == "":
            sub: dict = {}
            i += 1
            while i < len(lines) and lines[i].startswith((" ", "\t")):
                sm = re.match(r"^\s+([A-Za-z0-9_.-]+):\s*(.*)$", lines[i])
                if sm:
                    sub[sm.group(1)] = _unquote(sm.group(2))
                i += 1
            data[key] = sub
            continue
        data[key] = _unquote(val)
        i += 1
    return data


def read(path: Path) -> tuple[dict, str]:
    fm, body = split(path.read_text(encoding="utf-8"))
    return parse(fm), body


def dump(data: dict) -> str:
    """Serialise a flat dict to YAML frontmatter using JSON-style quoting (valid YAML)."""
    out = ["---"]
    for k, v in data.items():
        if v is None:
            continue
        if isinstance(v, (list, dict, bool, int, float)):
            out.append(f"{k}: {json.dumps(v)}")
        else:
            out.append(f"{k}: {json.dumps(str(v), ensure_ascii=False)}")
    out.append("---")
    return "\n".join(out) + "\n"
