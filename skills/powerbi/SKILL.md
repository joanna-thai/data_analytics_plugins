---
name: powerbi
description: >-
  Build and fix Power BI semantic models and reports end to end: star-schema
  modelling, relationships and cardinality, measures vs calculated columns, DAX
  (CALCULATE and filter context, time intelligence with a marked date table, YoY,
  YTD, running totals, % of parent, top-N, dynamic segmentation, SELECTEDVALUE,
  variables), Power Query M (query folding, parameters, incremental refresh),
  performance tuning (VertiPaq Analyzer, DAX Studio, Performance Analyzer), PBIP /
  TMDL projects for git and agent editing, row-level security, deployment pipelines
  and Microsoft Fabric semantic models. Use when the user mentions Power BI, PBI,
  DAX, measures, Power Query, M code, .pbix/.pbip/TMDL, semantic model, dataset,
  RLS, Fabric, or asks to build a dashboard/report when bi_tool is powerbi.
---

# Power BI

Deliver a correct, fast, maintainable semantic model first; visuals second.
Most Power BI problems are modelling problems that DAX gets blamed for.

## Project context first

Read `DATA_CONTEXT.md`: `bi_tool: powerbi`, the `warehouse` (decides storage
mode and folding), `key_metrics` definitions (become measures verbatim), fiscal
calendar (date table), and `Sensitive data` (drives RLS/OLS). If missing, look
for `*.pbip`, `*.SemanticModel/`, `*.tmdl`, `*.pbix` and suggest `/da-setup`.

## Workflow

1. **Clarify the report's questions and grain.** List the KPIs, dimensions to slice
   by, lowest grain needed, refresh frequency, audience, and security needs.
2. **Choose storage mode**:
   * *Import* (default): fastest; data ≲ a few GB compressed; scheduled refresh.
   * *DirectQuery*: near-real-time or data too large; push logic to the warehouse,
     keep DAX simple, ensure warehouse tables are clustered/partitioned for slicers.
   * *Composite / aggregations*: Import aggregates + DirectQuery detail.
   * *Direct Lake* (Fabric): Delta tables in OneLake, import-like speed, no refresh copy.
3. **Model a star schema** (see Modelling rules). Do transformations upstream
   (SQL/dbt) when possible; Power Query for light shaping only.
4. **Create a date table** and *Mark as date table*; one active relationship to
   each fact date; extra dates via inactive relationships + `USERELATIONSHIP`.
5. **Write measures** (never implicit aggregations) in a `_Measures` display
   folder table; base measures first, then derived ones built on them. Use
   [references/dax-patterns.md](references/dax-patterns.md).
6. **Validate numbers** against the warehouse with a SQL query at the same grain
   and filters (state the reconciliation in the report notes).
7. **Build visuals** following the `data-visualization` design rules and
   `bi-dashboards` layout; KPI cards → trend → breakdown → detail.
8. **Tune performance** (Performance Analyzer → DAX Studio server timings →
   VertiPaq Analyzer); fix the model before the DAX.
9. **Secure and ship**: RLS roles tested with *View as*, PBIP in git, deployment
   pipeline Dev → Test → Prod, endorsed/certified dataset, refresh schedule +
   failure alerts.

## Modelling rules

* **Star schema**: facts (numeric, events, FK keys) surrounded by dimensions
  (descriptive attributes). Snowflaked dimensions → flatten in Power Query/SQL.
* **Relationships**: one-to-many from dimension (1) to fact (*), **single**
  cross-filter direction. Bi-directional only for specific many-to-many bridge
  patterns, never as a default — it causes ambiguity and slow queries.
* **Many-to-many**: use a bridge table, or `TREATAS` in measures; avoid native
  M:M relationships between two facts.
* **Keys**: integer surrogate keys; hide all key columns and raw numeric fact
  columns from report view (users see measures, not columns).
* **Columns**: remove what no visual/measure uses; split datetime into date +
  time (or drop time); reduce cardinality (round decimals, avoid GUIDs, avoid
  unique text) — VertiPaq compresses by distinct values.
* **Calculated columns vs measures**: calculated columns are evaluated at refresh
  and stored (row context) — use only for slicing/grouping attributes that can't
  be computed upstream. Anything aggregated → measure (filter context). Prefer
  computing columns in SQL/Power Query over DAX calculated columns.
* **Naming**: business-friendly names with spaces (`Net Revenue`), measures
  formatted (format strings, not `FORMAT()`), descriptions on every measure,
  display folders by subject.
* **Date table**: contiguous dates covering all facts, generated in Power Query or
  SQL (or `CALENDAR`), includes fiscal columns from DATA_CONTEXT; disable *Auto
  date/time* in Options.

## DAX essentials

* **Filter context** decides everything. `CALCULATE(<expr>, <filters>)` modifies it;
  context transition turns row context into filter context (careful in iterators).
* **Variables** (`VAR … RETURN`) for readability and to avoid recomputation.
* **DIVIDE(n, d)** instead of `/` (safe division).
* Filter **columns, not tables**: `CALCULATE([Sales], 'Product'[Color] = "Red")`
  rather than `FILTER('Product', …)` over a whole table.
* Use `KEEPFILTERS` when a filter should intersect rather than overwrite slicers.
* Iterators (`SUMX`, `AVERAGEX`) over the smallest table possible.
* Ratios: `DIVIDE(SUM(num), SUM(den))` — never average pre-computed row ratios.
* Prefer `SELECTEDVALUE` over `VALUES` + `HASONEVALUE`; `ISINSCOPE` for hierarchy-
  level logic in matrices.
* Calculation groups (time intelligence, currency conversion) remove measure
  explosion; edit them in Tabular Editor or TMDL.

Copy-paste patterns (YoY, YTD, running total, % of parent, top-N + Others,
dynamic segmentation, new vs returning customers, semi-additive balances,
currency conversion, period comparison with field parameters):
[references/dax-patterns.md](references/dax-patterns.md).

## Power Query (M)

* Keep **query folding**: filter rows and remove columns as the *first* steps;
  check *View Native Query*. Steps like adding an index, `Table.Buffer`, or some
  merges on non-foldable sources break folding — move them late or upstream.
* **Parameters** for server/database/environment so deployment pipelines can
  rebind sources without editing queries.
* **Incremental refresh**: `RangeStart`/`RangeEnd` DateTime parameters, filter on
  them in a folding step, define the policy (archive N years, refresh N days),
  optionally *detect data changes* and real-time DirectQuery partition.
* Details and snippets: [references/power-query-m.md](references/power-query-m.md).

## Performance

1. **Performance Analyzer** (View ribbon): find slow visuals, copy their DAX query.
2. **DAX Studio**: run the query with *Server Timings* — high Formula Engine time
   → rewrite DAX; high Storage Engine time / many SE queries → model/cardinality.
3. **VertiPaq Analyzer** (in DAX Studio, *View Metrics*): biggest columns by size;
   drop or reduce cardinality.
4. Common fixes: remove bi-directional filters, replace `FILTER(table)` with
   column predicates, avoid `IFERROR`/`ISERROR`, limit visuals per page (≲ 8–10),
   use aggregations for DirectQuery, turn off *Auto date/time*, reduce high-
   cardinality slicers, avoid many-to-many where a star works.
5. Best Practice Analyzer rules (Tabular Editor) as a lint step in CI.

## PBIP / TMDL — Power BI as code

Save reports as **Power BI Project (.pbip)** with the **TMDL** model format to get
human-readable, diffable files that an agent can edit safely:

* `<Name>.SemanticModel/definition/tables/*.tmdl` — tables, columns, measures.
* `<Name>.Report/` — report definition (PBIR JSON when enabled).
* Edit measures directly in `.tmdl`, keep `formatString`, `displayFolder`,
  `description`; reopen in Power BI Desktop to validate.

Structure, syntax and git hygiene: [references/pbip-tmdl.md](references/pbip-tmdl.md).

## Security, deployment, Fabric

* **RLS**: roles with DAX filters on *dimension* tables, e.g.
  `'Region'[ManagerEmail] = USERPRINCIPALNAME()` or via a security mapping table.
  Test with *View as role* and with a real user in the service. **OLS** hides
  sensitive columns/tables. Workspace Admin/Member/Contributor roles bypass RLS.
* **Deployment**: deployment pipelines (Dev/Test/Prod) with parameter rules, or
  Fabric Git integration (Azure DevOps / GitHub) syncing the PBIP folders.
* **Fabric**: semantic models over Lakehouse/Warehouse via Direct Lake; use
  notebooks/dataflows Gen2 upstream; `semantic-link` (`sempy`) in Fabric notebooks
  to query models with Python (`sempy.fabric.evaluate_measure`).
* **XMLA endpoint** (Premium/Fabric capacity): deploy and manage models with
  Tabular Editor, ALM Toolkit, or scripts.

## Agent tooling options

* Edit PBIP/TMDL files directly (works with every agent, no extra install).
* **Power BI / Fabric MCP servers** let an agent query and modify semantic models
  (list tables, run DAX, create measures). Microsoft publishes a Power BI modeling
  MCP server and community servers exist — *verify current package names and
  install commands before recommending* (see `mcp/` in this repo for templates).
* DAX Studio / Tabular Editor CLI for running and testing DAX in CI.

## Pitfalls

* Totals that "don't add up" — the total row evaluates the measure in the total's
  filter context; use `SUMX(VALUES(dim[key]), [Measure])` if row-sum semantics are
  wanted, and document it.
* Time intelligence returning blanks — date table not marked, gaps in dates, or
  the fact's date column is datetime with time.
* `ALL` vs `ALLSELECTED` vs `REMOVEFILTERS` confusion — state the intended
  denominator in the measure description.
* Calculated tables/columns referencing measures that depend on slicers — they're
  computed at refresh, slicers never affect them.
* Sorting month names — add a month-number column and *Sort by column*.
* Averaging percentages across rows; summing semi-additive balances over time.

## References

* [references/dax-patterns.md](references/dax-patterns.md) — tested DAX patterns.
* [references/power-query-m.md](references/power-query-m.md) — M snippets, folding,
  parameters, incremental refresh, date table.
* [references/pbip-tmdl.md](references/pbip-tmdl.md) — project layout, TMDL syntax,
  git, CI checks.
