# MCP servers for warehouses & BI tools

The plugin ships **no MCP server enabled by default** — every data connection needs your
credentials and a deliberate choice of read-only scope. Copy the snippet for your agent,
keep only the servers you need, and put secrets in environment variables (never in
committed files).

> Package names and flags move fast. Everything below was checked against the vendors'
> READMEs in Dec 2026; re-check the linked repo before rolling out to a team.

| Source | Recommended server | Launch | Read-only switch | Env vars |
|---|---|---|---|---|
| DuckDB files / MotherDuck | [motherduckdb/mcp-server-motherduck](https://github.com/motherduckdb/mcp-server-motherduck) (MIT) | `uvx mcp-server-motherduck --db-path ./data/analytics.duckdb` | read-only unless `--read-write` (still has filesystem access) | `motherduck_token` (MotherDuck only, `--db-path md:`) |
| Postgres (+ Aurora, Supabase, Neon) | [crystaldba/postgres-mcp](https://github.com/crystaldba/postgres-mcp) (MIT) | `uvx postgres-mcp --access-mode=restricted` | `--access-mode=restricted` | `DATABASE_URI` |
| BigQuery | Google-managed remote MCP | HTTP `https://bigquery.googleapis.com/mcp` | IAM role (`roles/bigquery.dataViewer` + `jobUser`) | Google ADC / OAuth |
| BigQuery / Postgres / Snowflake / ClickHouse / Looker | [googleapis/mcp-toolbox](https://github.com/googleapis/mcp-toolbox) (Apache-2.0) | `npx -y @toolbox-sdk/server --prebuilt=bigquery --stdio` | `BIGQUERY_READONLY=true`, `BIGQUERY_MAXIMUM_BYTES_BILLED` | BigQuery: `BIGQUERY_PROJECT` · Snowflake: `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_ROLE` |
| Snowflake | Snowflake-managed MCP server (`CREATE MCP SERVER …`) | HTTP `https://<account_url>/api/v2/databases/<db>/schemas/<schema>/mcp-servers/<name>` | `SYSTEM_EXECUTE_SQL` tool with `read_only`, plus a read-only role | OAuth or PAT as bearer token (`SNOWFLAKE_PAT`) |
| Databricks | Databricks-managed MCP | HTTP `https://<workspace>/api/2.0/mcp/genie/<space_id>` · `/api/2.0/mcp/functions/<catalog>/<schema>` · `/api/2.0/mcp/sql` | Unity Catalog grants (`SELECT` only) | OAuth (`databricks auth login`) |
| Redshift | [awslabs redshift-mcp-server](https://github.com/awslabs/mcp/tree/main/src/redshift-mcp-server) (Apache-2.0) | `uvx awslabs.redshift-mcp-server@latest` | read-only by default (`ACCESS_MODE=read-write` opts in) | `AWS_PROFILE`, `AWS_REGION` |
| dbt | [dbt-labs/dbt-mcp](https://github.com/dbt-labs/dbt-mcp) (Apache-2.0) | `uvx dbt-mcp` | `DISABLE_SQL=true` (default) | `DBT_PROJECT_DIR`, `DBT_PATH`; dbt platform: `DBT_HOST`, `DBT_TOKEN`, `DBT_PROD_ENV_ID` |
| Power BI semantic models | [microsoft/powerbi-modeling-mcp](https://github.com/microsoft/powerbi-modeling-mcp) (MIT) | `npx -y @microsoft/powerbi-modeling-mcp@latest --start --readonly` | `--readonly` | Windows only locally; on macOS use Microsoft's hosted Power BI MCP |
| Tableau | [tableau/tableau-mcp](https://github.com/tableau/tableau-mcp) (Apache-2.0) | `npx -y @tableau/mcp-server@latest` | site role / PAT scope | `SERVER`, `SITE_NAME`, `PAT_NAME`, `PAT_VALUE` (Node ≥ 22.7.5) |

Snowflake-Labs/mcp and databrickslabs/mcp are deprecated in favour of the vendor-managed
servers above.

## Snippets per agent

| Agent | File in this folder | Where it goes |
|---|---|---|
| Claude Code | [claude.mcp.json](claude.mcp.json) | project `.mcp.json`, or `claude mcp add …` |
| Codex | [codex.config.toml](codex.config.toml) | `~/.codex/config.toml` (or `codex mcp add name -- cmd …`) |
| VS Code / Copilot | [vscode.mcp.json](vscode.mcp.json) | `.vscode/mcp.json` (uses secure `inputs` prompts) |
| Copilot CLI | [claude.mcp.json](claude.mcp.json) (same `mcpServers` shape) | `~/.copilot/mcp-config.json` |
| Cursor | [claude.mcp.json](claude.mcp.json) (same `mcpServers` shape) | `.cursor/mcp.json` |
| Gemini CLI | [claude.mcp.json](claude.mcp.json) → `mcpServers` key | `.gemini/settings.json` |
| Agent Plugins (`mcp.json`) | [agent-plugins.mcp.json](agent-plugins.mcp.json) | plugin root, if you fork this plugin for one warehouse |

One-liners:

```bash
claude mcp add duckdb -- uvx mcp-server-motherduck --db-path ./data/analytics.duckdb
codex mcp add duckdb -- uvx mcp-server-motherduck --db-path ./data/analytics.duckdb
gemini mcp add duckdb uvx mcp-server-motherduck --db-path ./data/analytics.duckdb
```

## Guardrails that apply regardless of server

1. Use a dedicated **read-only role / service principal** with access only to the schemas
   analysts need; set a query timeout and (BigQuery) a maximum-bytes-billed cap.
2. Tag agent queries (`QUERY_TAG`, BigQuery job labels, `application_name`) so cost and
   audit logs can attribute them.
3. The plugin's `guard_sql` hook asks before destructive SQL sent through any `mcp__*`
   tool; set `DA_SQL_READONLY=1` to block it outright.
