# Authoring guide

This repo has **one source of truth** for every component. Platform-specific files
(Copilot prompt files, Gemini TOML commands, Cursor rules, Codex prompts) are
*generated* from it by `tools/build.py`. Never hand-edit files under `dist/`.

| Component | Source of truth | Format |
|-----------|-----------------|--------|
| Skills    | `skills/<name>/SKILL.md` (+ `references/`, `scripts/`, `assets/`) | [Agent Skills](https://agentskills.io) standard |
| Commands  | `commands/<name>.md` | Markdown + YAML frontmatter (Claude Code format) |
| Agents    | `agents/<name>.md` | Markdown + YAML frontmatter (Claude Code subagent format) |
| Hooks     | `hooks/hooks.json` + `hooks/scripts/*.py` | Claude Code hooks JSON; scripts are stdlib Python |
| Always-on instructions | `AGENTS.md` | Plain markdown, read by Codex/Copilot/Cursor/Gemini/Claude |

## Skills

```
skills/<skill-name>/
├── SKILL.md            # required – frontmatter + concise workflow (< 300 lines)
├── references/*.md     # optional – deep material loaded only when needed
├── scripts/*.py        # optional – runnable helpers (stdlib first, optional deps)
└── assets/*            # optional – templates, sample files
```

Frontmatter (portable subset — works in every agent):

```yaml
---
name: sql-analysis            # kebab-case, must equal the folder name, ≤ 64 chars
description: >-               # ≤ 1024 chars. WHAT it does + WHEN to use it (trigger words!)
  Write correct, readable analytical SQL ... Use when the user asks to query ...
---
```

Body conventions (keep the same section order so agents learn the shape):

1. `# Title` – one line on the outcome.
2. `## Project context first` – always: read `DATA_CONTEXT.md` (created by the
   `data-project-context` skill / `/da-setup`) to learn dialect, warehouse, BI tool,
   naming conventions and metric definitions. If it is missing, infer from the repo
   and suggest running `/da-setup`.
3. `## Workflow` – numbered steps the agent follows.
4. `## Rules` / `## Pitfalls` – crisp, testable bullets. Prefer "do X because Y".
5. `## Techstack variants` – how the workflow changes per stack (SQL dialect,
   pandas vs polars, Power BI vs Excel …). Link to `references/` for depth.
6. `## References` – relative links, one line each saying *when* to open it.

Writing style: imperative, specific, no fluff. Code examples must be runnable and
dialect-labelled. Never hard-code credentials — always environment variables or
the platform's secret manager.

## Scripts

* Python ≥ 3.9, `#!/usr/bin/env python3`, `argparse` with `--help`.
* Standard library first. Optional heavy deps (`pandas`, `duckdb`, `scipy`,
  `openpyxl`, `sqlglot`) are imported lazily with a clear install hint.
* No network access, no writes outside the paths given as arguments.
* Reference them from SKILL.md as `python3 <skill-dir>/scripts/<name>.py`.

## Commands

```yaml
---
description: One line shown in the command picker
argument-hint: "[table or file] [question]"
---
```

Body uses `$ARGUMENTS` for user input. Keep commands thin: they orchestrate
skills and agents rather than duplicating their content.

## Agents

```yaml
---
name: sql-expert
description: When the main agent should delegate to this specialist (be concrete).
tools: Read, Grep, Glob, Bash      # omit to inherit all tools
model: inherit
---
```

Body = system prompt: role, operating procedure, output contract, guardrails.

## Validate before committing

```bash
python3 tools/validate.py && python3 tools/build.py && python3 -m pytest -q tests
```
