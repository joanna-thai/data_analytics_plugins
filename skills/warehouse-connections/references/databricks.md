# Databricks

## Auth options (best first)

| Who | Method | Notes |
|-----|--------|-------|
| Human, laptop | OAuth user-to-machine (U2M): `databricks auth login --host …` | Token cached in `~/.databrickscfg` profile, auto-refresh |
| Automation / agent | OAuth machine-to-machine with a service principal (`DATABRICKS_CLIENT_ID` / `DATABRICKS_CLIENT_SECRET`) | Preferred over PATs |
| Legacy | Personal access token (`DATABRICKS_TOKEN`) | Set short expiry; may be disabled by admins |

All Databricks SDKs/CLI share **unified authentication**: env vars or a
`~/.databrickscfg` profile selected with `DATABRICKS_CONFIG_PROFILE`.

## Environment variables

```
DATABRICKS_HOST=https://adb-1234567890123456.7.azuredatabricks.net   # or *.cloud.databricks.com / *.gcp.databricks.com
DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/abcdef1234567890            # SQL warehouse → Connection details
DATABRICKS_WAREHOUSE_ID=abcdef1234567890
DATABRICKS_CONFIG_PROFILE=DEFAULT
DATABRICKS_TOKEN=…                   # secret (PAT) – only if not using OAuth
DATABRICKS_CLIENT_ID=… / DATABRICKS_CLIENT_SECRET=…   # secret (service principal)
```

## Python — SQL warehouse

```bash
pip install databricks-sql-connector pandas pyarrow
```
```python
import os
from databricks import sql

host = os.environ["DATABRICKS_HOST"].removeprefix("https://")
kwargs = {"server_hostname": host, "http_path": os.environ["DATABRICKS_HTTP_PATH"]}
if os.getenv("DATABRICKS_TOKEN"):
    kwargs["access_token"] = os.environ["DATABRICKS_TOKEN"]
else:
    kwargs["auth_type"] = "databricks-oauth"          # browser-based U2M

with sql.connect(**kwargs) as conn, conn.cursor() as cur:
    cur.execute("SELECT region, SUM(amount) AS revenue FROM main.sales.orders "
                "WHERE order_date >= :start GROUP BY region", {"start": "2024-01-01"})
    df = cur.fetchall_arrow().to_pandas()
```

## Python — SDK / Statement Execution API (no driver, works with any auth)

```python
from databricks.sdk import WorkspaceClient
w = WorkspaceClient()                                   # unified auth
resp = w.statement_execution.execute_statement(
    warehouse_id=os.environ["DATABRICKS_WAREHOUSE_ID"], statement="SELECT 1", wait_timeout="30s")
print(resp.status.state, resp.result.data_array)
```

Databricks Connect (run PySpark from your IDE against a cluster/serverless):
`from databricks.connect import DatabricksSession; spark = DatabricksSession.builder.serverless().getOrCreate()`.

## CLI

```bash
databricks auth login --host "$DATABRICKS_HOST"     # OAuth U2M, writes profile
databricks auth describe                            # which auth is in effect (no secrets)
databricks warehouses list
```

## MCP for agents

Databricks offers managed MCP servers (Unity Catalog functions, Genie spaces,
Vector Search, DBSQL) plus community/Labs servers. Use a service principal or
OAuth with `SELECT`-only Unity Catalog grants.
**Verify current package name / endpoint in `mcp/README.md`.**

## Troubleshooting

* `Invalid access token` → expired PAT or wrong workspace host.
* Warehouse "starting" timeouts → serverless warehouses start fast; classic ones can take minutes; raise `_socket_timeout` or pre-start.
* `TABLE_OR_VIEW_NOT_FOUND` → use three-level names `catalog.schema.table`; check `USE CATALOG` grants.
