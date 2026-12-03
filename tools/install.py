#!/usr/bin/env python3
"""Vendor the toolkit into a project (or your user profile) for agents without a
plugin system — or when a team wants the files committed alongside its code.

Native plugin installs are preferred where available (see docs/installation.md):
  Claude Code : /plugin marketplace add <owner>/data_analytics_plugins
  Codex       : codex plugin marketplace add <owner>/data_analytics_plugins
  Copilot CLI : copilot plugin install <owner>/data_analytics_plugins
  Gemini CLI  : gemini extensions install https://github.com/<owner>/data_analytics_plugins

Examples:
  python3 tools/install.py --agent copilot --target ~/code/my-analytics-repo
  python3 tools/install.py --agent codex --scope user
  python3 tools/install.py --agent all --target . --dry-run
  python3 tools/install.py --agent cursor --target . --link   # symlink skills (stay in sync)

Nothing is overwritten unless --force is given. The always-on instructions are
inserted into AGENTS.md (or the agent's equivalent) between
<!-- data-analytics:start --> / <!-- data-analytics:end --> markers, so re-running
updates them in place without touching the rest of the file.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
DIST = ROOT / "dist"
SNIPPET = (ROOT / "templates" / "AGENTS.snippet.md").read_text(encoding="utf-8")
MARK_START, MARK_END = "<!-- data-analytics:start -->", "<!-- data-analytics:end -->"
AGENTS = ["claude", "codex", "copilot", "cursor", "gemini"]


class Installer:
    def __init__(self, target: Path, dry_run: bool, force: bool, link: bool):
        self.target, self.dry, self.force, self.link = target, dry_run, force, link
        self.actions: list[str] = []
        self.skipped: list[str] = []

    # -- primitives ---------------------------------------------------------------
    def _rel(self, p: Path) -> str:
        try:
            return str(p.relative_to(self.target))
        except ValueError:
            return str(p)

    def copy_tree(self, src: Path, dest: Path) -> None:
        if dest.exists() or dest.is_symlink():
            if not self.force:
                self.skipped.append(f"{self._rel(dest)} (exists; use --force)")
                return
            if not self.dry:
                if dest.is_symlink() or dest.is_file():
                    dest.unlink()
                else:
                    shutil.rmtree(dest)
        self.actions.append(("link " if self.link else "copy ") + self._rel(dest))
        if self.dry:
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        if self.link:
            dest.symlink_to(src.resolve(), target_is_directory=src.is_dir())
        elif src.is_dir():
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(src, dest)

    def copy_glob(self, src_dir: Path, pattern: str, dest_dir: Path, rename=None) -> None:
        for f in sorted(src_dir.glob(pattern)):
            self.copy_tree(f, dest_dir / (rename(f.name) if rename else f.name))

    def write_file(self, dest: Path, text: str) -> None:
        if dest.exists() and not self.force:
            self.skipped.append(f"{self._rel(dest)} (exists; use --force)")
            return
        self.actions.append("write " + self._rel(dest))
        if not self.dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")

    def upsert_snippet(self, dest: Path, body: str | None = None, header: str = "") -> None:
        block = (body or SNIPPET).strip() + "\n"
        if dest.exists():
            text = dest.read_text(encoding="utf-8")
            if MARK_START in text and MARK_END in text:
                new = re.sub(re.escape(MARK_START) + r".*?" + re.escape(MARK_END) + r"\n?",
                             lambda _: block, text, flags=re.S)
                verb = "update"
            else:
                new = text.rstrip() + "\n\n" + block
                verb = "append to"
        else:
            new, verb = header + block, "create"
        self.actions.append(f"{verb} {self._rel(dest)} (data-analytics block)")
        if not self.dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(new, encoding="utf-8")

    def skills(self, dest_dir: Path, workflows: bool = True) -> None:
        for s in sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").is_file()):
            self.copy_tree(s, dest_dir / s.name)
        if workflows:
            for s in sorted((DIST / "workflow-skills").iterdir()):
                self.copy_tree(s, dest_dir / s.name)

    def hooks_bundle(self, dest_dir: Path, settings_path: Path, shape: str) -> None:
        """Copy hook scripts and write a hooks config with absolute paths."""
        self.copy_tree(ROOT / "hooks" / "scripts", dest_dir)
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        abs_dir = str(dest_dir.resolve())
        text = json.dumps(hooks).replace("${CLAUDE_PLUGIN_ROOT}/hooks/scripts", abs_dir)
        hooks = json.loads(text)
        if shape == "codex":
            self.write_file(settings_path, json.dumps({"hooks": hooks}, indent=2) + "\n")
        else:  # claude settings.json – print merge instructions instead of editing user settings
            self.skipped.append(
                f"hooks not auto-merged into {self._rel(settings_path)} — add this under \"hooks\":\n"
                + json.dumps(hooks, indent=2))

    # -- agents -------------------------------------------------------------------
    def install(self, agent: str, scope: str) -> None:
        t = self.target
        home = Path.home()
        if agent == "claude":
            base = home / ".claude" if scope == "user" else t / ".claude"
            self.skills(base / "skills", workflows=False)
            self.copy_glob(ROOT / "agents", "*.md", base / "agents")
            self.copy_glob(ROOT / "commands", "*.md", base / "commands")
            self.hooks_bundle(base / "hooks" / "data-analytics", base / "settings.json", "claude")
            self.upsert_snippet(home / ".claude" / "CLAUDE.md" if scope == "user" else t / "CLAUDE.md")
        elif agent == "codex":
            base = home if scope == "user" else t
            self.skills(base / ".agents" / "skills")
            codex_dir = home / ".codex" if scope == "user" else t / ".codex"
            self.copy_glob(DIST / "codex" / "agents", "*.toml", codex_dir / "agents")
            self.hooks_bundle(codex_dir / "hooks" / "data-analytics", codex_dir / "hooks.json", "codex")
            self.upsert_snippet(codex_dir / "AGENTS.md" if scope == "user" else t / "AGENTS.md")
        elif agent == "copilot":
            if scope == "user":
                self.skills(home / ".copilot" / "skills")
            else:
                gh = t / ".github"
                self.skills(gh / "skills", workflows=False)
                self.copy_glob(DIST / "copilot" / ".github" / "agents", "*.agent.md", gh / "agents")
                self.copy_glob(DIST / "copilot" / ".github" / "prompts", "*.prompt.md", gh / "prompts")
                self.copy_tree(DIST / "copilot" / ".github" / "instructions" / "data-analytics.instructions.md",
                               gh / "instructions" / "data-analytics.instructions.md")
        elif agent == "cursor":
            if scope == "user":
                self.skipped.append("cursor: user scope not supported — install the plugin from the Cursor "
                                    "marketplace or use --scope project")
                return
            self.copy_tree(DIST / "cursor" / "rules" / "data-analytics.mdc", t / ".cursor" / "rules" / "data-analytics.mdc")
            self.copy_glob(DIST / "cursor" / "commands", "*.md", t / ".cursor" / "commands")
            self.skills(t / ".cursor" / "skills", workflows=False)
            self.upsert_snippet(t / "AGENTS.md")
        elif agent == "gemini":
            base = home / ".gemini" if scope == "user" else t / ".gemini"
            self.copy_glob(ROOT / "commands", "*.toml", base / "commands")
            self.skills((home if scope == "user" else t) / ".agents" / "skills", workflows=False)
            self.upsert_snippet(base / "GEMINI.md" if scope == "user" else t / "GEMINI.md")
        else:
            raise SystemExit(f"unknown agent {agent}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", required=True, choices=AGENTS + ["all"])
    ap.add_argument("--scope", choices=["project", "user"], default="project")
    ap.add_argument("--target", default=".", help="project directory (scope=project)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    ap.add_argument("--link", action="store_true", help="symlink instead of copy (stays in sync with this repo)")
    args = ap.parse_args(argv)

    target = Path(os.path.expanduser(args.target)).resolve()
    if args.scope == "project" and not target.is_dir():
        print(f"error: target {target} is not a directory", file=sys.stderr)
        return 2
    if not (DIST / "workflow-skills").is_dir():
        print("error: dist/ missing — run python3 tools/build.py first", file=sys.stderr)
        return 2
    inst = Installer(target, args.dry_run, args.force, args.link)
    for agent in (AGENTS if args.agent == "all" else [args.agent]):
        inst.install(agent, args.scope)

    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}{len(inst.actions)} action(s) for --agent {args.agent} --scope {args.scope}"
          + (f" in {target}" if args.scope == "project" else " in your home directory"))
    for a in inst.actions:
        print(f"  {prefix}{a}")
    if inst.skipped:
        print("skipped / manual steps:")
        for s in inst.skipped:
            print("  - " + s.replace("\n", "\n    "))
    print("next: open your agent in the project and run /da-setup (or ask it to use the "
          "data-project-context skill) to create DATA_CONTEXT.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
