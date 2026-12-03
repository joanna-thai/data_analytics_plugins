#!/usr/bin/env python3
"""Validate the repository: skills (Agent Skills spec), commands, agents, manifests,
hooks, helper scripts, relative links and generated files.

Usage: python3 tools/validate.py [--strict]
  --strict  also fail on warnings (e.g. SKILL.md over 300 lines)
"""
from __future__ import annotations

import argparse
import json
import py_compile
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _frontmatter as fmx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PORTABLE_SKILL_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
COMMAND_KEYS = {"description", "argument-hint", "allowed-tools", "model", "disable-model-invocation"}
AGENT_KEYS = {"name", "description", "tools", "disallowedTools", "model", "skills", "color", "effort", "maxTurns"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")

errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def check_links(path: Path, body: str) -> None:
    for target in LINK_RE.findall(body):
        if re.match(r"^[a-z]+://|^mailto:", target) or target.startswith(("<", "$")):
            continue
        if not (path.parent / target).exists():
            err(f"{path.relative_to(ROOT)}: broken relative link -> {target}")


def check_skills() -> list[str]:
    names = []
    for d in sorted((ROOT / "skills").iterdir()):
        if not d.is_dir():
            continue
        skill = d / "SKILL.md"
        rel = skill.relative_to(ROOT)
        if not skill.is_file():
            err(f"{d.relative_to(ROOT)}: missing SKILL.md")
            continue
        try:
            meta, body = fmx.read(skill)
        except ValueError as e:
            err(f"{rel}: {e}")
            continue
        name, desc = str(meta.get("name", "")), str(meta.get("description", ""))
        names.append(name)
        if name != d.name:
            err(f"{rel}: name '{name}' must equal folder name '{d.name}'")
        if not NAME_RE.match(name) or len(name) > 64:
            err(f"{rel}: invalid name '{name}' (lowercase a-z0-9 and single hyphens, ≤64)")
        if not 20 <= len(desc) <= 1024:
            err(f"{rel}: description length {len(desc)} not in 20..1024")
        if "use when" not in desc.lower() and "use for" not in desc.lower() and "use this" not in desc.lower():
            warn(f"{rel}: description should say when to use it ('Use when …')")
        extra = set(meta) - PORTABLE_SKILL_KEYS
        if extra:
            err(f"{rel}: non-portable frontmatter keys {sorted(extra)}")
        lines = body.count("\n")
        if lines > 500:
            err(f"{rel}: body {lines} lines (> 500, spec limit)")
        elif lines > 300:
            warn(f"{rel}: body {lines} lines (> 300 house limit; move detail to references/)")
        if "DATA_CONTEXT.md" not in body and name != "data-project-context":
            warn(f"{rel}: does not mention DATA_CONTEXT.md (project context first)")
        check_links(skill, body)
        for ref in d.rglob("*.md"):
            if ref != skill:
                check_links(ref, ref.read_text(encoding="utf-8"))
    return names


def check_md_components(folder: str, allowed: set[str], need_name: bool) -> list[str]:
    names = []
    for f in sorted((ROOT / folder).glob("*.md")):
        rel = f.relative_to(ROOT)
        try:
            meta, body = fmx.read(f)
        except ValueError as e:
            err(f"{rel}: {e}")
            continue
        if not str(meta.get("description", "")).strip():
            err(f"{rel}: missing description")
        if need_name and meta.get("name") != f.stem:
            err(f"{rel}: name must equal file name '{f.stem}'")
        extra = set(meta) - allowed
        if extra:
            warn(f"{rel}: unexpected frontmatter keys {sorted(extra)}")
        if folder == "commands" and "$ARGUMENTS" not in body and meta.get("argument-hint"):
            warn(f"{rel}: has argument-hint but body does not use $ARGUMENTS")
        names.append(f.stem)
    return names


def check_cross_refs(skill_names: list[str], agent_names: list[str]) -> None:
    known = set(skill_names) | set(agent_names)
    texts = list((ROOT / "commands").glob("*.md")) + list((ROOT / "agents").glob("*.md")) + \
        list((ROOT / "skills").glob("*/SKILL.md")) + [ROOT / "templates" / "AGENTS.snippet.md"]
    for f in texts:
        for ref in re.findall(r"`([a-z0-9-]+)` (?:skill|agent)", f.read_text(encoding="utf-8")):
            if ref not in known:
                err(f"{f.relative_to(ROOT)}: references unknown skill/agent `{ref}`")
    snippet = (ROOT / "templates" / "AGENTS.snippet.md").read_text(encoding="utf-8")
    for s in skill_names:
        if s not in snippet:
            warn(f"templates/AGENTS.snippet.md: skill '{s}' not listed under 'Skills available'")


def check_manifests() -> None:
    versions = {}
    for rel in [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "plugin.json",
                ".cursor-plugin/plugin.json", "gemini-extension.json"]:
        p = ROOT / rel
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError) as e:
            err(f"{rel}: {e}")
            continue
        if rel.endswith("marketplace.json"):
            for k in ("name", "owner", "plugins"):
                if k not in data:
                    err(f"{rel}: missing '{k}'")
            for pl in data.get("plugins", []):
                if pl.get("name") != "data-analytics" or "source" not in pl:
                    err(f"{rel}: plugin entry must have name data-analytics and a source")
                versions[rel] = pl.get("version")
        else:
            if data.get("name") != "data-analytics":
                err(f"{rel}: name must be 'data-analytics'")
            versions[rel] = data.get("version")
    if len(set(versions.values())) > 1:
        err(f"manifest versions differ: {versions}")
    # Agent Plugins closed schema
    allowed = {"$schema", "name", "version", "description", "author", "homepage", "repository", "license",
               "keywords", "extensions"}
    data = json.loads((ROOT / "plugin.json").read_text())
    extra = set(data) - allowed
    if extra:
        err(f"plugin.json: keys not allowed by Agent Plugins schema: {sorted(extra)}")


def check_hooks_and_scripts() -> None:
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())
    if "hooks" not in hooks:
        err("hooks/hooks.json: missing top-level 'hooks'")
    for event, groups in hooks.get("hooks", {}).items():
        for g in groups:
            for h in g.get("hooks", []):
                cmd = h.get("command", "")
                m = re.search(r"/hooks/scripts/([\w.]+)", cmd)
                if not m or not (ROOT / "hooks" / "scripts" / m.group(1)).is_file():
                    err(f"hooks.json {event}: command references missing script: {cmd}")
                if "|| true" not in cmd:
                    warn(f"hooks.json {event}: command should fail open with '|| true'")
    for py in list(ROOT.glob("hooks/scripts/*.py")) + list(ROOT.glob("skills/*/scripts/*.py")) + \
            list(ROOT.glob("tools/*.py")):
        try:
            py_compile.compile(str(py), doraise=True, cfile=None)
        except py_compile.PyCompileError as e:
            err(f"{py.relative_to(ROOT)}: does not compile: {e.msg}")
        if "skills/" in py.as_posix() and "/scripts/" in py.as_posix():
            txt = py.read_text(encoding="utf-8")
            if "__name__" in txt and "argparse" not in txt:
                warn(f"{py.relative_to(ROOT)}: CLI script without argparse --help")


def check_generated() -> None:
    proc = subprocess.run([sys.executable, str(ROOT / "tools" / "build.py"), "--check"],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        err("generated files out of date:\n" + proc.stdout.strip())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    skills = check_skills()
    check_md_components("commands", COMMAND_KEYS, need_name=False)
    agents = check_md_components("agents", AGENT_KEYS, need_name=True)
    check_cross_refs(skills, agents)
    check_manifests()
    check_hooks_and_scripts()
    check_generated()
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(skills)} skills, {len(agents)} agents, "
          f"{len(list((ROOT / 'commands').glob('*.md')))} commands — "
          f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
