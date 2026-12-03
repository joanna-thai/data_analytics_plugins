# Adapting the toolkit to your project, industry and stack

The plugin is generic on purpose. You specialise it in three layers. Start with the first
and only go further when you need to.

## Layer 1: `DATA_CONTEXT.md` (every project, 5 minutes)

Run `/da-setup` in the project. The `data-project-context` skill:

1. runs `detect_stack.py`, which scans dependency files, dbt/BI project files, SQL dialect
   fingerprints and env-var *names* (never values)
2. asks at most 5 questions: warehouse, industry and key metrics, BI tool, Python flavour,
   sensitive-data rules
3. writes `DATA_CONTEXT.md` from the template, pre-filled from
   [industry profiles](../skills/data-project-context/references/industry-profiles.md)

Commit the file. From then on:
- The `SessionStart` hook injects it into every session (Claude Code, Codex).
- Every skill reads it first. SQL is written in your dialect, charts go to your BI tool,
  metrics use your definitions.
- `sql_lint` lints in your dialect.

Keep it short and factual. Link to your data dictionary or dbt docs rather than pasting them.
Anything outside the `<!-- auto:start/end -->` markers is yours and is never overwritten.

## Layer 2: company skills next to the bundled ones

Encode knowledge the generic skills can't have. Create skills in your project's skills folder:
`.claude/skills/` for Claude Code, `.agents/skills/` for Codex/Cursor/Gemini,
`.github/skills/` for Copilot.

```
.agents/skills/acme-metrics/SKILL.md          # official metric definitions + SQL
.agents/skills/acme-warehouse-guide/SKILL.md  # which tables to use, known gotchas, partition keys
.agents/skills/acme-report-style/SKILL.md     # brand palette, Power BI template, exec-summary format
```

A good company skill:

```markdown
---
name: acme-metrics
description: Official ACME metric definitions (active customer, net revenue, churn, NRR) with
  reference SQL for Snowflake. Use whenever computing or explaining any ACME KPI.
---
# ACME metrics
| Metric | Definition | Table | SQL |
...
## Gotchas
- `fct_orders` before 2023-04 double-counts marketplace orders; filter `is_marketplace = false`.
```

Tips:
- Start from `/define-metric` output (the `metrics-and-kpis` spec) for each KPI.
- Put large tables of columns in `references/` so the skill body stays small.
- Name-prefix them (`acme-`) so they never collide with plugin updates.

## Layer 3: fork and edit the plugin

Fork this repo when you need to change behaviour for a whole organisation:

| Want to… | Edit |
|---|---|
| Change the always-on rules | `templates/AGENTS.snippet.md` |
| Add or remove a warehouse | `skills/warehouse-connections/references/<name>.md`, `mcp/` |
| Add a BI tool | `skills/bi-dashboards/references/<tool>.md` + the router table in `skills/data-visualization/SKILL.md` |
| Tighten safety (e.g. block all writes) | `hooks/scripts/guard_sql.py` or set `DA_SQL_READONLY=1` in the team environment |
| Add a specialist | `agents/<name>.md` (frontmatter `name`, `description`, `tools`, `model`) |
| Add a workflow command | `commands/<name>.md` |
| Pre-wire your warehouse MCP | add `.mcp.json` (Claude) / `mcp.json` (Agent Plugins) from `mcp/` with your host names |

Then:

```bash
python3 tools/build.py && python3 tools/validate.py && python3 -m pytest -q
```

Bump `version` in all manifests (`validate.py` checks they match) and push. Teammates get the
update through `/plugin update` (Claude Code) or the equivalent command in their agent.

## Industry examples

| Industry | What to put in DATA_CONTEXT / company skills |
|---|---|
| E-commerce / retail | GMV vs net revenue rules, returns window, attribution model, promo calendar |
| B2B SaaS | MRR movement definitions, logo vs revenue churn, fiscal calendar, account hierarchy |
| Fintech / banking | Regulatory reporting cut-offs, PCI scope, fraud label lag, currency conversion source |
| Healthcare | PHI classes and minimum cell size, claims lag / IBNR, coding systems (ICD-10, CPT) |
| Manufacturing / supply chain | OEE formula, unit conversions, shift calendars, OTIF definition |
| Media / marketing | Attribution windows, viewability standards, deduped reach logic |

The [industry profiles](../skills/data-project-context/references/industry-profiles.md) list
starter metrics and pitfalls for 13 industries.

## Stack-specific notes

| Stack choice | What changes automatically | What you may add |
|---|---|---|
| Plain SQL, no warehouse access from the agent | Agents give you SQL plus the validation queries to run yourself | Paste results back, or export CSVs to `data/` and use DuckDB |
| DuckDB on local files | Zero-setup: `profile_data.py` and DuckDB SQL work immediately | `mcp/` DuckDB server for interactive querying |
| Snowflake / Databricks / BigQuery | Dialect, cost guardrails, connection test | A read-only role and the vendor-managed MCP server |
| dbt | `analytics-engineer` agent, sqlfluff via dbt templater | `dbt-mcp` server, semantic-layer metrics |
| Power BI | DAX/M patterns, PBIP/TMDL editing in git | Power BI modeling MCP (Windows) |
| Excel-first teams | Native editable charts, formula-driven summaries | A branded template workbook in `assets/` |
| Notebooks | Notebook hygiene, house chart style | `nbstripout` pre-commit hook |
