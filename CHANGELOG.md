# Changelog

All notable changes to this project are documented here. Versions follow SemVer, and the
version in every manifest must match (checked by `tools/validate.py`).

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
