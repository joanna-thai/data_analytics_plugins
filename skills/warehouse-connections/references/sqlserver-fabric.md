# SQL Server, Azure SQL, Microsoft Fabric Warehouse / SQL endpoint, Synapse

All speak TDS (T-SQL). Fabric Warehouses and Lakehouse SQL analytics endpoints
accept **Microsoft Entra ID only** (no SQL logins).

## Auth options (best first)

| Who | Method |
|-----|--------|
| Human | Entra ID interactive / `az login` + `DefaultAzureCredential` token |
| Automation | Entra service principal or managed identity |
| On-prem SQL Server | Windows integrated (`Trusted_Connection=yes`) or SQL login |

## Environment variables

```
MSSQL_SERVER=myserver.database.windows.net          # Fabric: <id>.datawarehouse.fabric.microsoft.com
MSSQL_DATABASE=analytics                            # Fabric: warehouse / lakehouse name
MSSQL_DRIVER=ODBC Driver 18 for SQL Server
MSSQL_AUTH=ActiveDirectoryInteractive               # or ActiveDirectoryServicePrincipal, ActiveDirectoryMsi, SqlPassword
MSSQL_USER=…            # UPN or SP client id
MSSQL_PASSWORD=…        # secret (SQL login or SP secret)
AZURE_TENANT_ID / AZURE_CLIENT_ID / AZURE_CLIENT_SECRET   # for DefaultAzureCredential (secret)
```

## Python — pyodbc + Entra token (works for Azure SQL, Fabric, Synapse)

```bash
# install Microsoft ODBC Driver 18 first (brew install msodbcsql18 / apt msodbcsql18)
pip install pyodbc azure-identity pandas
```
```python
import os, struct, pyodbc
from azure.identity import DefaultAzureCredential

token = DefaultAzureCredential().get_token("https://database.windows.net/.default").token
token_bytes = token.encode("utf-16-le")
attrs = {1256: struct.pack(f"<I{len(token_bytes)}s", len(token_bytes), token_bytes)}  # SQL_COPT_SS_ACCESS_TOKEN

conn = pyodbc.connect(
    f"Driver={{{os.getenv('MSSQL_DRIVER', 'ODBC Driver 18 for SQL Server')}}};"
    f"Server=tcp:{os.environ['MSSQL_SERVER']},1433;Database={os.environ['MSSQL_DATABASE']};"
    "Encrypt=yes;TrustServerCertificate=no;APP=analysis-adhoc;ApplicationIntent=ReadOnly",
    attrs_before=attrs, timeout=30)
cur = conn.cursor()
cur.execute("SELECT TOP (10) region, SUM(amount) AS revenue FROM sales.orders WHERE order_date >= ? GROUP BY region", "2024-01-01")
rows = cur.fetchall()
```

Simpler interactive variant: add `Authentication=ActiveDirectoryInteractive;UID=you@corp.com`
to the connection string and drop the token. Microsoft's newer `mssql-python`
driver (no separate ODBC install) supports `Authentication=ActiveDirectoryDefault` — check availability for your platform.

pandas: `pd.read_sql("SELECT …", conn)` works with pyodbc (UserWarning about
SQLAlchemy is harmless) or create a SQLAlchemy engine with `mssql+pyodbc://` and
`creator=lambda: conn`.

## CLI

```bash
# go-sqlcmd (brew install sqlcmd / winget install sqlcmd)
sqlcmd -S "$MSSQL_SERVER" -d "$MSSQL_DATABASE" --authentication-method ActiveDirectoryDefault -Q "SELECT 1 AS ok"
```

## MCP for agents

Microsoft provides MCP servers for SQL (MSSQL MCP samples, Azure MCP Server
with SQL tools) and for Fabric. Use Entra auth and a `db_datareader` role.
**Verify current package name in `mcp/README.md`.**

## Troubleshooting

* `Login failed for user '<token-identified principal>'` → the Entra identity has no user in that database: `CREATE USER [x@corp.com] FROM EXTERNAL PROVIDER; ALTER ROLE db_datareader ADD MEMBER [x@corp.com];` (Fabric: share the warehouse / workspace role).
* `SSL Provider: certificate verify failed` → don't set `TrustServerCertificate=yes` in production; fix the CA chain.
* `Data source name not found` → ODBC driver not installed or name differs (`odbcinst -q -d`).
