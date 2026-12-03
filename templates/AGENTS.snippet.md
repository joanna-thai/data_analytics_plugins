<!-- data-analytics:start -->
## Data analytics working agreement

These rules apply to every data task in this project (SQL, Python, dbt, BI, stats, ML).

**Context first**
- Read `DATA_CONTEXT.md` before analysis: SQL dialect, warehouse, Python stack, BI tool,
  metric definitions, time zone, sensitive-data rules, known gotchas. If it is missing,
  offer to create it (`/da-setup` or the `data-project-context` skill).
- Prefer modelled sources (dbt marts / semantic layer / certified datasets) over raw tables.

**Correctness before speed**
- State the output **grain**, filters, time window and time zone before writing a query.
- Verify primary-key uniqueness and join cardinality; aggregate before joining to avoid fan-out.
- Handle NULLs deliberately; use half-open date ranges (`>= start AND < end`).
- Reconcile headline numbers against an independent source (dashboard, finance total, row count).
- Report uncertainty: effect sizes with confidence intervals, sample sizes, caveats.
  Say "associated with" unless the design supports causal claims.

**Safety**
- Default to read-only. Never run DDL/DML (`DROP`, `DELETE`, `UPDATE`, `TRUNCATE`,
  `CREATE OR REPLACE`, `MERGE`) or `dbt --full-refresh` / prod targets without explicit approval.
- Never hard-code or echo credentials; use environment variables, SSO, key-pair auth or a secret manager.
- Cost-aware querying: filter partitions, avoid `SELECT *` on large tables, sample/LIMIT while exploring.
- Keep row-level personal data out of chat, logs, notebooks outputs and shared files; aggregate and
  suppress small cells.

**Craft**
- SQL: named CTEs, one step each, dialect-correct syntax, comments for business logic.
- Python: reproducible scripts/notebooks (run top-to-bottom), pinned deps, fixed seeds, no hidden state.
- Charts: title states the insight, honest axes, sorted, labelled, colour-blind-safe; build in the
  audience's tool (Power BI, Excel, Tableau, Looker, Streamlit, Python).
- Write-ups: answer first, quantified findings, recommended action, caveats, reproducibility notes.

**Skills available** (load the one that matches the task): data-project-context, sql-analysis,
sql-performance, python-data-analysis, warehouse-connections, dbt-analytics-engineering,
data-cleaning, exploratory-data-analysis, data-quality, statistical-analysis, ab-testing,
ml-modeling, time-series-forecasting, metrics-and-kpis, metric-investigation, data-visualization,
powerbi, excel-reporting, bi-dashboards, analysis-reporting, data-privacy-governance.
<!-- data-analytics:end -->
