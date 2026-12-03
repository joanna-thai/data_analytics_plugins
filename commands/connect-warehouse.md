---
description: Configure and test a connection (Python + optional MCP server) to Snowflake, Databricks, BigQuery, Redshift, Postgres, SQL Server/Fabric, DuckDB…
argument-hint: "[warehouse name]"
---

Help me connect to: $ARGUMENTS (if empty, use `warehouse` from DATA_CONTEXT.md, else ask).

Follow the `warehouse-connections` skill:
1. Open the reference for that warehouse; recommend the auth method that fits
   (SSO/OAuth, key-pair, PAT, service account, IAM) and a **read-only role**.
2. List the environment variables I need to set — never ask me to paste secrets
   into the chat or into files that are committed. Check `.gitignore` covers `.env`.
3. Once I confirm the variables are set, run the skill's `scripts/test_connection.py`
   and interpret the result.
4. Offer the matching MCP server snippet from the plugin's `mcp/` folder for my agent
   tool (Claude Code, Codex, Copilot/VS Code, Cursor, Gemini) with read-only flags.
5. Record the env var *names* (not values) in DATA_CONTEXT.md.
