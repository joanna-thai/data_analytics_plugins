---
description: Health-check the data toolkit setup — DATA_CONTEXT.md, Python deps, warehouse connection, MCP servers, hooks
---

Run a setup health check and report a ✅/⚠️/❌ table:
1. `DATA_CONTEXT.md` exists, has dialect/warehouse/bi_tool and was reviewed in the last 90 days.
2. Python ≥ 3.9 available; which optional libs are installed (pandas, polars, duckdb,
   scipy, statsmodels, scikit-learn, matplotlib, plotly, openpyxl, xlsxwriter, sqlglot,
   sqlfluff, dbt) — `python3 -c "import importlib.util as u; ..."`.
3. Warehouse: env var names from DATA_CONTEXT.md are set (check presence only, never print
   values); run `skills/warehouse-connections/scripts/test_connection.py` if configured.
4. MCP: list configured data MCP servers if the agent exposes them.
5. `.gitignore` covers `.env`, credentials files, and large data folders.
Suggest the single most valuable fix.
