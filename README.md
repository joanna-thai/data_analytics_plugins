# Data Analytics Toolkit for AI coding agents

A plugin that turns Claude Code, OpenAI Codex, GitHub Copilot, Cursor and Gemini CLI into a
careful **data analyst and data scientist** you can point at any project, in any industry, on
any stack.

It contains **21 skills, 18 commands, 10 specialist agents and 5 safety/context hooks**. It covers
SQL on every major warehouse, Python, dbt, EDA, data quality, statistics, A/B testing, ML,
forecasting, metric investigations and reporting in **Power BI, Excel, Tableau, Looker,
Streamlit or Python**.

```
/da-setup                       → detects your stack, writes DATA_CONTEXT.md (dialect, warehouse, BI tool, metrics)
/investigate-metric "EMEA conversion dropped 40% last week"
                                → parallel agents: data-quality check + driver decomposition + external research
/visualize orders.csv "revenue trend by channel" --tool excel
                                → native, editable Excel chart (or Power BI measure, Plotly, Tableau calc …)
```

## Why this plugin

- **It adapts to your project.** `/da-setup` scans the repo, asks at most 5 questions and
  writes `DATA_CONTEXT.md`. That file records your SQL dialect, warehouse, Python flavour, BI
  tool, industry, metric definitions and sensitive-data rules. A `SessionStart` hook injects it
  into every session, so every skill makes choices that fit your stack.
- **It works on any stack.** Each skill has a *Techstack variants* section covering:
  - Snowflake · Databricks · BigQuery · Redshift · Postgres · SQL Server/Fabric · DuckDB/MotherDuck · ClickHouse
  - pandas · polars · PySpark · dbt · Power BI/DAX · Excel · Tableau · Looker · Streamlit
- **It puts correctness first.** Skills check grain and join fan-out, reconcile numbers, report
  effect sizes with confidence intervals, and check for leakage. They don't treat every finding
  as significant.
- **It is safe by default.**
  - Destructive SQL (`DROP`, `DELETE` without `WHERE`, `CREATE OR REPLACE`, `dbt --full-refresh`, prod targets) needs your confirmation, whether it runs through the shell or an MCP tool.
  - Hard-coded credentials are blocked.
  - Row-level PII is kept out of outputs.
- **It runs specialist agents in parallel.** Explorers, a SQL expert, a statistician, a data
  scientist, a metric investigator, a viz designer, an analytics engineer, an external
  researcher and a skeptical reviewer. `/deep-dive` and `/investigate-metric` coordinate them.
- **There is one source of truth.** Skills follow the open [Agent Skills](https://agentskills.io)
  standard. `tools/build.py` generates the Copilot, Cursor, Codex and Gemini variants.

## Install

Full per-tool details,
including team rollout and MCP setup, are in [docs/installation.md](docs/installation.md).

| Agent | Install |
|---|---|
| **Claude Code** | `/plugin marketplace add joanna-thai/data_analytics_plugins` then `/plugin install data-analytics@data-analytics-plugins` |
| **OpenAI Codex** | `codex plugin marketplace add joanna-thai/data_analytics_plugins` then `codex plugin add data-analytics@data-analytics-plugins` |
| **GitHub Copilot CLI** | `copilot plugin install joanna-thai/data_analytics_plugins` |
| **VS Code (Copilot)** | add the repo under the `chat.plugins.marketplaces` setting, **or** vendor it: `python3 tools/install.py --agent copilot --target <your-repo>` |
| **Cursor** | install from the Cursor plugin marketplace (`.cursor-plugin/`), **or** `python3 tools/install.py --agent cursor --target <your-repo>` |
| **Gemini CLI** | `gemini extensions install https://github.com/joanna-thai/data_analytics_plugins` |
| **Any other agent** (anything that reads `AGENTS.md` + `.agents/skills`) | `python3 tools/install.py --agent codex --target <your-repo>` |

Then, inside your data project:

```text
/da-setup            # or: "use the data-project-context skill to set up this project"
/connect-warehouse   # optional: test a connection, add a read-only MCP server
```

## What's inside

### Skills (`skills/`, Agent Skills format; loaded on demand)

| Area | Skill | What it gives the agent |
|---|---|---|
| Setup | `data-project-context` | Stack detector script, DATA_CONTEXT template, starter profiles for 13 industries |
| SQL | `sql-analysis` | Grain-first SQL, join/NULL/date pitfalls, pattern library (cohorts, funnels, retention, sessionization, gaps & islands, SCD as-of joins), dialect cheat-sheet |
| | `sql-performance` | Explain plans, pruning, clustering, spills, warehouse cost controls |
| | `warehouse-connections` | Auth, env-var conventions, read-only roles and MCP options per warehouse, plus `test_connection.py` |
| | `dbt-analytics-engineering` | Layering, tests, contracts, incremental models, snapshots, semantic layer, slim CI |
| Python | `python-data-analysis` | pandas / polars / DuckDB / PySpark idioms and equivalence tables, reproducible layout, notebook hygiene |
| | `data-cleaning` | Types, time zones, dedupe, missing values, outliers, messy keys, reshaping (SQL and Python) |
| Understand | `exploratory-data-analysis` | EDA workflow, SQL profiling per dialect, `profile_data.py` (CSV/Parquet/Excel/JSONL → markdown) |
| | `data-quality` | DQ dimensions, check catalogue, reconciliation, tooling, `dq_check.py` with JSON/YAML checks |
| | `data-privacy-governance` | PII/PHI/PCI handling, suppression, pseudonymisation, `pii_scan.py` |
| Stats & ML | `statistical-analysis` | Test selection, assumptions, effect sizes, regression, causal-inference primer |
| | `ab-testing` | Design, power, SRM, CUPED, sequential pitfalls, `ab_test.py` (sample size, analysis, SRM) |
| | `ml-modeling` | Framing, leakage checklist, sklearn pipelines, evaluation, interpretability, fairness, MLflow |
| | `time-series-forecasting` | Baselines, ETS/ARIMA/Prophet/statsforecast/GBM, backtesting, MASE/WAPE, intervals |
| Business | `metrics-and-kpis` | Metric spec template, driver trees, semantic layers, SQL metric library |
| | `metric-investigation` | "Why did X move?" playbook, mix/rate decomposition, `contribution_analysis.py` |
| Communicate | `data-visualization` | Chart chooser, design rules, a router to the right BI tool, `chart_style.py` house style |
| | `powerbi` | Star schema, DAX patterns, Power Query M, PBIP/TMDL for git, RLS, performance |
| | `excel-reporting` | Native Excel charts, formulas, tables, `build_excel_report.py` |
| | `bi-dashboards` | Dashboard design plus Tableau, Looker/LookML, Looker Studio, Metabase/Superset, Streamlit |
| | `analysis-reporting` | Answer-first write-ups, exec summary and report templates, review checklist |

### Commands (`commands/`)

| Command | Purpose |
|---|---|
| `/da-setup` | Detect the stack and write `DATA_CONTEXT.md` |
| `/da-doctor` | Health-check the setup |
| `/connect-warehouse` | Set up a connection and test it |
| `/explore-data`, `/profile-data` | Explore a dataset; profile a file |
| `/write-query` | Turn a question into validated SQL |
| `/optimize-query` | Speed up or cut the cost of a query |
| `/validate-data` | Data-quality audit |
| `/visualize`, `/build-dashboard` | Charts and dashboards in your tool |
| `/ab-test design\|analyze` | Experiment design or readout |
| `/investigate-metric` | Root cause of a metric movement |
| `/deep-dive` | Multi-agent research on an open question |
| `/forecast` | Time-series forecast |
| `/build-model` | Predictive model |
| `/define-metric` | Metric spec and semantic-layer snippet |
| `/write-report` | Answer-first write-up |
| `/review-analysis` | QA review before sharing |

### Specialist agents (`agents/`)

| Agent | Delegate when… |
|---|---|
| `data-explorer` | You need a read-only data map (grain, keys, join paths, quirks). Run one per source in parallel. |
| `sql-expert` | The SQL is complex, suspicious, slow, or needs translating to another dialect |
| `data-quality-auditor` | You need validation, reconciliation, or checks to add |
| `statistician` | The question is about significance, experiments, or causal claims |
| `data-scientist` | The work is prediction, forecasting, segmentation, or a model review |
| `metric-investigator` | You need to explain why a KPI moved |
| `viz-designer` | You want charts or dashboards in the project's BI tool |
| `analytics-engineer` | The work is dbt models, tests, or semantic-layer metrics |
| `data-researcher` | You need external benchmarks, methods, or vendor docs (never sends internal data) |
| `analysis-reviewer` | A result needs a skeptical QA pass before it is shared |

### Hooks (`hooks/`; all fail open; disable with `DA_HOOKS_DISABLE=1` or `=guard_sql,sql_lint`)

| Hook | Event | Does |
|---|---|---|
| `session_context` | SessionStart | Injects `DATA_CONTEXT.md`, or suggests `/da-setup` in a data repo |
| `prompt_router` | UserPromptSubmit | Suggests the right skill or agent, for example "why did X drop" → metric-investigation |
| `guard_sql` | PreToolUse (Bash, `mcp__*`) | Asks before destructive SQL or dbt prod/full-refresh. `DA_SQL_READONLY=1` blocks it instead. |
| `secret_guard` | PreToolUse (Write/Edit) | Blocks hard-coded passwords, tokens, private keys, and connection strings that contain a password |
| `sql_lint` | PostToolUse (Write/Edit `.sql`) | Runs sqlfluff in your dialect, plus NULL/UNION/BETWEEN correctness checks |

### Command-line helpers (`bin/`; on `PATH` automatically in Claude Code)

| Command | Wraps |
|---|---|
| `da-profile <file>` | EDA profile of CSV/TSV/JSONL/Parquet/Excel |
| `da-dq-check <file> --config checks.json` | Declarative data-quality checks, CI-friendly exit code |
| `da-ab-test sample-size\|analyze-proportions\|analyze-means\|srm` | Experiment calculator |
| `da-contribution <csv> --period-col … --base … --compare …` | Mix/rate and segment contribution analysis |
| `da-pii-scan <files>` | PII scan with masked samples |
| `da-sql-check <file.sql>` | SQL risk lint and dialect transpile |
| `da-excel-report <csv> -o report.xlsx` | Excel report with a Table, live formulas and a native chart |
| `da-test-connection` | Warehouse connection test from env vars |
| `da-detect-stack` | Stack detection for `DATA_CONTEXT.md` |

In other agents, run the scripts directly: `python3 skills/<skill>/scripts/<script>.py`.

### Connections (`mcp/`)

The [mcp/README.md](mcp/README.md) covers read-only MCP server setups for DuckDB/MotherDuck,
Postgres, BigQuery, Snowflake, Databricks, Redshift, dbt, Power BI and Tableau. It has
ready-to-paste snippets for Claude Code, Codex, VS Code, Copilot CLI, Cursor and Gemini. No
server is enabled by default.

## Try it in 2 minutes

[examples/README.md](examples/README.md) has a synthetic e-commerce dataset with planted
problems: duplicate rows, NULL channels, a refund, and a conversion incident in one region.
The walkthrough has you find each of them with the commands.

## Adapt it to your company

See [docs/customization.md](docs/customization.md). In short:
1. Run `/da-setup` and commit `DATA_CONTEXT.md`.
2. Add company skills (metric definitions, table guides) next to the bundled ones.
3. Fork and edit skills. Run `python3 tools/build.py` to regenerate the per-agent files.

## Repository layout

```
.claude-plugin/        Claude Code manifest + marketplace (also read by Codex & Copilot)
plugin.json            Agent Plugins 1.0 manifest (Codex, Copilot CLI, VS Code, Cursor)
.cursor-plugin/        Cursor plugin manifest
gemini-extension.json  Gemini CLI extension manifest (+ GEMINI.md, commands/*.toml)
skills/                21 skills (source of truth)
commands/              18 commands (source of truth: *.md; *.toml generated for Gemini)
agents/                10 specialist agents (source of truth)
hooks/                 hooks.json + stdlib-Python hook scripts
bin/                   da-* command wrappers for the helper scripts (on PATH in Claude Code)
com.github.copilot/    generated Copilot agent profiles
dist/                  generated per-agent files used by tools/install.py
mcp/                   MCP server snippets per agent
templates/             AGENTS.md snippet (always-on working agreement)
tools/                 build.py · install.py · validate.py
examples/  tests/  docs/
```

## Development

```bash
python3 tools/build.py      # regenerate dist/, GEMINI.md, commands/*.toml, Copilot agents
python3 tools/validate.py   # spec checks: skills, commands, agents, manifests, hooks, links
python3 -m pytest -q        # hook and script tests
claude --plugin-dir .       # try the plugin locally in Claude Code
```

For conventions, see [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/authoring.md](docs/authoring.md).

## Prior art and credits

These public projects informed the design. No code was copied.
- [anthropics/knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins) `data` plugin: the context-extractor idea and the pre-delivery QA checklist.
- [wshobson/agents](https://github.com/wshobson/agents): write once and generate output per agent.
- [astronomer/agents](https://github.com/astronomer/agents) and [dbt-labs/dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills): warehouse-init and dbt skill patterns.
- [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills): deterministic profiling scripts that the LLM then interprets.
- [github/awesome-copilot](https://github.com/github/awesome-copilot): Power BI and Copilot conventions.
- [agentskills.io](https://agentskills.io) and [agent-plugins.org](https://agent-plugins.org/specification): the open specifications.

## License

MIT. See [LICENSE](LICENSE).
