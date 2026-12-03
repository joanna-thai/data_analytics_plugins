---
name: warehouse-connections
description: >-
  Connect safely to data warehouses and databases from Python, the command line
  and AI agents (MCP servers): Snowflake, Databricks, BigQuery, Redshift,
  Postgres, SQL Server / Azure SQL / Microsoft Fabric / Synapse, DuckDB /
  MotherDuck and ClickHouse. Covers auth methods (key-pair, OAuth/SSO, personal
  access tokens, service accounts, IAM, Entra ID), environment-variable
  conventions, read-only roles, query tags, cost and timeout guardrails, and a
  connection test script. Use when the user needs to connect, authenticate,
  configure credentials, set up an MCP database server, fix a connection or auth
  error, or pull warehouse data into pandas/polars.
---

# Warehouse connections

Get a working, **least-privilege, secret-free-in-code** connection to the
project's warehouse, verified with `SELECT 1`.

## Project context first

Read `DATA_CONTEXT.md` for `warehouse` and `credentials_env_vars` (names only).
Reuse existing connection code/config in the repo (`profiles.yml`,
`connections.toml`, `databricks.yml`, `.env.example`, a `db.py` helper) instead of
inventing a new pattern. If no context file exists, suggest `/da-setup`.

## Workflow

1. **Identify engine + auth method** the organisation uses (SSO/OAuth is the
   usual answer for humans; key-pair / service principal / workload identity
   for automation). Prefer, in order: SSO/OAuth → key-pair or token from a
   secret manager → password (avoid; Snowflake is phasing out single-factor
   password sign-in).
2. **Put secrets in the environment**, never in code, notebooks, `DATA_CONTEXT.md`
   or chat. Use a local `.env` (gitignored) loaded with `python-dotenv`, the OS
   keychain, or the platform's secret manager (Databricks secrets, AWS Secrets
   Manager, Azure Key Vault, GCP Secret Manager). Commit only `.env.example`
   with variable *names*.
3. **Install the minimal connector** (see the reference for the engine).
4. **Test the connection** — the script never prints secret values:
   ```bash
   python3 <this-skill-dir>/scripts/test_connection.py --engine snowflake
   python3 <this-skill-dir>/scripts/test_connection.py --check-only   # env + packages, no network
   ```
5. **Apply guardrails** for every session: read-only role, small
   warehouse/compute, query tag/label, statement timeout, row limits during
   exploration (see table below).
6. **Optional — give the agent live access via MCP**: use the snippet for the
   engine in the repo's `mcp/` folder (read-only mode, scoped role). Confirm the
   user wants the agent to run queries directly before enabling it.

## Rules

* Never echo, log, or write credential values. Refer to env var names only.
* Use a **read-only** role/user for analysis. Writes (CTAS, temp tables) go to
  a personal/sandbox schema, never to production schemas, and only when asked.
* Always parameterise queries (`cursor.execute(sql, params)`); never build SQL
  with f-strings from user input.
* Close connections / use context managers; don't leave warehouses running.
* Tag queries so cost is attributable (Snowflake `QUERY_TAG`, BigQuery job
  labels, Databricks query tags / warehouse naming).
* Pull **aggregates**, not raw tables, into Python; use the connector's Arrow
  fetch (`fetch_pandas_all`, `to_dataframe`, `fetchall_arrow`) for speed.
* Corporate networks: if you hit SSL/proxy errors, check `HTTPS_PROXY`,
  `REQUESTS_CA_BUNDLE` / `SSL_CERT_FILE` rather than disabling verification.

## Guardrails per engine

| Engine | Read-only | Tag | Timeout | Cost cap |
|--------|-----------|-----|---------|----------|
| Snowflake | role with `USAGE` + `SELECT` only | `ALTER SESSION SET QUERY_TAG='…'` | `STATEMENT_TIMEOUT_IN_SECONDS` | XS warehouse, resource monitor |
| BigQuery | `roles/bigquery.dataViewer` + `jobUser` | job `labels` | `job_timeout_ms` | `maximum_bytes_billed`, dry run |
| Databricks | UC `SELECT`/`USE` grants only | warehouse per team; query tags (verify) | `STATEMENT_TIMEOUT` | small/serverless warehouse, auto-stop |
| Redshift | user in read-only group | `SET query_group TO '…'` | `statement_timeout` | WLM rules / serverless usage limits |
| Postgres | `pg_read_all_data` or schema `SELECT` | `application_name` | `statement_timeout` | read replica |
| SQL Server / Fabric | `db_datareader` | `APP=` in conn string | `Connection Timeout` / query timeout | Fabric capacity / workload mgmt |
| DuckDB | `read_only=True` | — | — | `memory_limit` |
| ClickHouse | `readonly=1` profile | `log_comment` setting | `max_execution_time` | `max_bytes_to_read` |

## Techstack variants

One reference per engine, each with: auth options, env vars, minimal Python,
CLI one-liner, pandas/polars fetch, and the recommended MCP server.

| Engine | Reference |
|--------|-----------|
| Snowflake | [references/snowflake.md](references/snowflake.md) |
| Databricks | [references/databricks.md](references/databricks.md) |
| BigQuery | [references/bigquery.md](references/bigquery.md) |
| Redshift | [references/redshift.md](references/redshift.md) |
| Postgres (incl. Aurora, Cloud SQL, Supabase, Neon) | [references/postgres.md](references/postgres.md) |
| SQL Server, Azure SQL, Fabric, Synapse | [references/sqlserver-fabric.md](references/sqlserver-fabric.md) |
| DuckDB, MotherDuck | [references/duckdb-motherduck.md](references/duckdb-motherduck.md) |
| ClickHouse | [references/clickhouse.md](references/clickhouse.md) |
| Anything with a SQLAlchemy URL | `test_connection.py --engine sqlalchemy` with `DATABASE_URL` |

## References

* `references/<engine>.md` — open the one matching `warehouse` in `DATA_CONTEXT.md`.
* `scripts/test_connection.py` — `--help` lists engines and the env vars each reads.
* MCP server package names change quickly: **verify the current package name in
  `mcp/README.md`** before installing.
