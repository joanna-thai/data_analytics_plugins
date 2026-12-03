# Contributing

Thanks for helping analysts get better help from their agents. Please read
[AGENTS.md](AGENTS.md) and [docs/authoring.md](docs/authoring.md) first.

## Adding a skill
1. `mkdir -p skills/<kebab-name>/{references,scripts}` and write `SKILL.md`, using an
   existing skill as the model (`skills/data-project-context` is the reference example).
2. Use a `description` that says what the skill does **and when to use it**, with the words
   users actually type ("why did revenue drop", "DAX measure", "sample size").
3. Add the skill name to the "Skills available" list in `templates/AGENTS.snippet.md` and
   to the README table.
4. Add tests for any script: `tests/test_<name_with_underscores>.py`.

## Adding a warehouse, BI tool or agent platform
- Warehouse: `skills/warehouse-connections/references/<engine>.md`, a profiling-query row in
  `skills/exploratory-data-analysis/references/sql-profiling.md`, a dialect column in
  `skills/sql-analysis/references/dialects.md`, and an MCP row in `mcp/README.md`.
- BI tool: `skills/bi-dashboards/references/<tool>.md` plus the router table in
  `skills/data-visualization/SKILL.md`.
- Agent platform: an emitter in `tools/build.py`, a branch in `tools/install.py`, and a row
  in the compatibility matrix in `docs/installation.md`.

## Checks (CI runs the same)
```bash
python3 tools/build.py && python3 tools/validate.py --strict && python3 -m pytest -q
```

## Releasing
Bump `version` in all five manifests and add a `CHANGELOG.md` entry. Tag `vX.Y.Z`.
