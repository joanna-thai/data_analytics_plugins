# Snowflake

## Auth options (best first)

| Who | Method | Notes |
|-----|--------|-------|
| Human, laptop | SSO: `authenticator="externalbrowser"` | Opens browser; no secret stored |
| Automation / agent | Key-pair (RSA, encrypted private key) | Public key set on user: `ALTER USER x SET RSA_PUBLIC_KEY='…'` |
| Automation | OAuth (client credentials / external OAuth) or Programmatic Access Token (PAT) | PAT is passed in place of a password; scope to a role |
| Legacy | Password (+ MFA) | Single-factor password sign-in is being phased out — migrate |

## Environment variables

```
SNOWFLAKE_ACCOUNT=myorg-myaccount          # org-account identifier, no .snowflakecomputing.com
SNOWFLAKE_USER=ANALYST_JDOE
SNOWFLAKE_ROLE=ANALYST_RO
SNOWFLAKE_WAREHOUSE=ANALYST_XS
SNOWFLAKE_DATABASE=ANALYTICS
SNOWFLAKE_SCHEMA=MARTS
SNOWFLAKE_AUTHENTICATOR=externalbrowser    # or SNOWFLAKE_JWT for key-pair
SNOWFLAKE_PRIVATE_KEY_PATH=~/.ssh/snowflake_rsa_key.p8
SNOWFLAKE_PRIVATE_KEY_PASSPHRASE=…         # secret
SNOWFLAKE_PASSWORD=…                       # secret (password or PAT)
```

Alternative: `~/.snowflake/connections.toml` (shared by the Python connector,
Snowflake CLI and many tools) and `SNOWFLAKE_DEFAULT_CONNECTION_NAME`:

```toml
[analyst]
account = "myorg-myaccount"
user = "ANALYST_JDOE"
authenticator = "externalbrowser"
role = "ANALYST_RO"
warehouse = "ANALYST_XS"
```
Keep the file `chmod 600`.

## Python

```bash
pip install "snowflake-connector-python[pandas]"
```
```python
import os
import snowflake.connector

conn = snowflake.connector.connect(
    account=os.environ["SNOWFLAKE_ACCOUNT"],
    user=os.environ["SNOWFLAKE_USER"],
    authenticator=os.getenv("SNOWFLAKE_AUTHENTICATOR", "externalbrowser"),
    private_key_file=os.getenv("SNOWFLAKE_PRIVATE_KEY_PATH"),          # key-pair (connector ≥ 3.x)
    private_key_file_pwd=os.getenv("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"),
    role=os.getenv("SNOWFLAKE_ROLE"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
    database=os.getenv("SNOWFLAKE_DATABASE"),
    schema=os.getenv("SNOWFLAKE_SCHEMA"),
    session_parameters={"QUERY_TAG": "analysis:adhoc", "STATEMENT_TIMEOUT_IN_SECONDS": 600},
)
# or: snowflake.connector.connect(connection_name="analyst")   # from connections.toml

with conn.cursor() as cur:
    cur.execute("SELECT region, SUM(amount) AS revenue FROM fct_orders WHERE order_date >= %s GROUP BY 1",
                ("2024-01-01",))
    df = cur.fetch_pandas_all()          # Arrow-based, fast
conn.close()
```

Snowpark (pushes DataFrame ops into Snowflake):
`from snowflake.snowpark import Session; session = Session.builder.config("connection_name", "analyst").create()`.

## CLI

```bash
pip install snowflake-cli     # provides `snow`
snow connection test -c analyst
snow sql -c analyst -q "SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE()"
```

## MCP for agents

Snowflake-Labs MCP server (Cortex Search/Analyst + SQL execution with
configurable allowed statement types) or Snowflake's managed MCP server.
Configure with a read-only role and restrict SQL to `SELECT`.
**Verify current package name in `mcp/README.md`.**

## Troubleshooting

* `250001 Could not connect` → wrong account identifier format (use `org-account`, or the locator incl. region e.g. `xy12345.eu-west-1`).
* `JWT token is invalid` → public key not set on that user, or clock skew.
* `No active warehouse` → set `warehouse=` or `USE WAREHOUSE`; role lacks `USAGE` on it.
* `Object does not exist or not authorized` → role lacks grants; check `SHOW GRANTS TO ROLE`.
