---
name: data-project-context
description: >-
  Adapt the data-analytics toolkit to the current project by detecting its tech
  stack (SQL dialect, warehouse, Python libraries, dbt, BI tool), industry and
  conventions, then writing or updating a DATA_CONTEXT.md profile that every other
  data skill and agent reads first. Use when starting work in a new data repo, when
  the user runs /da-setup, asks to "set up", "configure", "onboard" or "adapt" the
  plugin, or when DATA_CONTEXT.md is missing or stale.
---

# Data project context

Produce a short, accurate `DATA_CONTEXT.md` at the project root so all other
skills can make stack-correct choices (dialect, libraries, chart tool, metric
definitions) without asking the same questions again.

## Project context first

If `DATA_CONTEXT.md` already exists, read it and **update** it — never overwrite
human-written sections (anything outside `<!-- auto:start -->`/`<!-- auto:end -->`
markers is human-owned).

## Workflow

1. **Detect automatically** (no questions yet):
   ```bash
   python3 <this-skill-dir>/scripts/detect_stack.py --root . --format markdown
   ```
   It scans dependency files, dbt/BI project files, SQL files and connection
   configs (never reading secret values) and prints a draft profile.
2. **Fill the gaps by asking** — at most 5 concise questions, only for what
   detection could not answer. Priority order:
   1. Primary warehouse / database and SQL dialect.
   2. Industry + the 3–5 business metrics that matter most (and how they are defined).
   3. Visualisation / reporting destination (Power BI, Excel, Tableau, Looker,
      notebooks, Streamlit …).
   4. Python flavour (pandas / polars / PySpark) and notebook vs scripts.
   5. Sensitive data constraints (PII, HIPAA, PCI, GDPR) and where outputs may go.
3. **Write `DATA_CONTEXT.md`** from [assets/DATA_CONTEXT.template.md](assets/DATA_CONTEXT.template.md).
   Keep it under ~120 lines; link to existing docs (data dictionary, dbt docs,
   metric layer) instead of copying them.
4. **Suggest connections**: point to the matching section of
   `skills/warehouse-connections` and, if the user wants live querying from the
   agent, the MCP server snippet in `mcp/` for their warehouse.
5. **Confirm**: show the user a 5-line summary of what was recorded and what
   was assumed.

## Rules

* Never write credentials, hostnames with tokens, or connection strings with
  passwords into `DATA_CONTEXT.md`. Record *which* env vars hold them instead
  (e.g. `SNOWFLAKE_ACCOUNT`, `DATABRICKS_HOST`).
* Record facts, not guesses: mark anything inferred with `(inferred)`.
* Metric definitions must state grain, filter, numerator/denominator and time
  zone — ambiguity here is the #1 source of wrong analyses.
* Re-run detection when dependency files change; update the `Last reviewed` date.

## How other skills use it

| Field in DATA_CONTEXT.md | Used for |
|--------------------------|----------|
| `sql_dialect` | `sql-analysis`, `sql-performance`, `dbt-analytics-engineering` choose syntax |
| `warehouse` | `warehouse-connections`, cost-aware querying |
| `python_stack` | `python-data-analysis`, `exploratory-data-analysis` pick pandas/polars/spark |
| `bi_tool` | `data-visualization` routes to `powerbi`, `excel-reporting`, `bi-dashboards` |
| `industry` + `key_metrics` | `metrics-and-kpis`, `metric-investigation`, reporting language |
| `sensitive_data` | `data-privacy-governance` and the secret/PII hooks |

## References

* [references/industry-profiles.md](references/industry-profiles.md) — starter
  metrics, entities and pitfalls per industry; use to pre-fill step 2.
