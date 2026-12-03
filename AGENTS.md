# AGENTS.md: working on this repository

This repo **is** a multi-agent plugin for data analysts and data scientists. These
instructions are for agents and humans *developing* the plugin. The instructions the plugin
gives to *users'* agents live in `templates/AGENTS.snippet.md`.

## Layout and sources of truth
- `skills/<name>/SKILL.md` (+ `references/`, `scripts/`, `assets/`): Agent Skills standard.
  Portable frontmatter only (`name`, `description`, optionally `license`, `compatibility`,
  `metadata`, `allowed-tools`).
- `commands/*.md`, `agents/*.md`: Claude Code format. They are converted for the other agents.
- `hooks/hooks.json` + `hooks/scripts/*.py`: stdlib Python only, and they must fail open.
- `templates/AGENTS.snippet.md`: the always-on working agreement installed into user projects.
- **Generated (never edit by hand):** `dist/`, `com.github.copilot/`, `commands/*.toml`,
  `GEMINI.md`. Regenerate them with `python3 tools/build.py`.
- Manifests: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `plugin.json`
  (Agent Plugins 1.0, closed schema), `.cursor-plugin/plugin.json`, `gemini-extension.json`.
  Keep `name` = `data-analytics` and the versions identical.

## Before you finish any change
```bash
python3 tools/build.py && python3 tools/validate.py && python3 -m pytest -q
```

## Conventions
- Follow `docs/authoring.md`: section order in skills, a "Use when …" description of 1024
  characters or less, and a SKILL.md body under 300 lines. Move depth into `references/`.
- Every skill starts with "Project context first" (read `DATA_CONTEXT.md`).
- Scripts: Python ≥ 3.9, argparse `--help`, the standard library first, optional imports
  loaded lazily with an install hint. No network access, and never print secrets or raw PII.
  Add a test in `tests/` for every script. It must pass without the optional dependencies.
- Code examples are labelled with their dialect and are runnable. Never put credentials in
  examples; use environment variables.
- Mark vendor facts that change quickly (package names, flags) with "verify current".
