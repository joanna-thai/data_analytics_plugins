# Changelog

All notable changes to this project are documented here. Versions follow SemVer, and the
version in every manifest must match (checked by `tools/validate.py`).

## [0.1.2] - 2026-12-03

Fixes from a live test of the installed plugin in Claude Code (10/12 checks passed).

### Fixed
- `profile_data.py` and `dq_check.py` no longer treat the text "NA" (and "null", "None", …) as
  missing — it made region "NA" (North America) look 43% null. Only empty strings are missing by
  default; opt in with `--null-tokens "NA,N/A"` (or `"null_tokens"` in the DQ config). The profiler
  now flags null-like text for a human to decide. Excel input is read with `keep_default_na=False`.
- `/profile-data` no longer pastes the whole free-text argument into the shell command.
- `sql_lint` hook now runs the same rule set as the `sql-analysis` skill's `sql_check.py`
  (`SELECT *`, comma joins, NOT IN, BETWEEN on timestamps, destructive statements), falling back to
  its built-in checks when hooks are vendored without the skills.
- Excel reports written with xlsxwriter store cached formula results, so previews and
  non-calculating readers show real numbers instead of 0; openpyxl output forces recalc on open.
- Guard messages say explicitly that a block is intentional, not a hook crash.

### Added
- `bin/` command wrappers (`da-profile`, `da-dq-check`, `da-ab-test`, `da-contribution`, `da-pii-scan`,
  `da-sql-check`, `da-excel-report`, `da-test-connection`, `da-detect-stack`), on PATH in Claude Code,
  so subagents don't have to hunt for script paths.
- `excel-reporting` skill: start from the report script; cached results and chart-honesty rules.

## [0.1.1] - 2026-12-03

### Fixed
- `detect_stack.py` now suggests DuckDB (local files) for projects that contain only CSV/Parquet/JSONL
  data files and no warehouse configuration, instead of reporting every field as unknown.
- CI installs Python via `setup-uv`, so the 3.9 job still runs on Ubuntu 26.04 runners.

### Added
- Tests for `detect_stack.py`.

## [0.1.0] - 2026-12-03

### Added
- 21 skills (Agent Skills format) covering project context, SQL, performance, Python,
  warehouse connections, dbt, cleaning, EDA, data quality, privacy, statistics, A/B testing,
  ML, forecasting, metrics, metric investigation, visualization, Power BI, Excel, BI
  dashboards and reporting.
- 18 commands, including `/da-setup`, `/investigate-metric`, `/deep-dive`, `/visualize` and
  `/review-analysis`.
- 10 specialist agents.
- 5 hooks: session context, prompt router, destructive-SQL guard, secret guard, SQL lint.
- Manifests for Claude Code (plugin + marketplace), Agent Plugins 1.0 (Codex, Copilot CLI,
  VS Code, Cursor), the Cursor plugin and the Gemini CLI extension.
- `tools/build.py` (per-agent generation), `tools/install.py` (vendoring) and
  `tools/validate.py`.
- MCP snippets for DuckDB, Postgres, BigQuery, Snowflake, Databricks, Redshift, dbt,
  Power BI and Tableau.
- A synthetic example dataset with planted issues and a walkthrough.
