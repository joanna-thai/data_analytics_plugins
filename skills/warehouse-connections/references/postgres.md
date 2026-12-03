# Postgres (incl. Aurora/RDS, Cloud SQL, Azure Database, Supabase, Neon)

## Auth options

| Method | Notes |
|--------|-------|
| Password via libpq env vars or `~/.pgpass` (chmod 600) | Most common |
| Cloud IAM tokens (RDS IAM auth, Cloud SQL IAM, Entra ID for Azure) | Short-lived tokens as password |
| Client certificates (`sslcert`/`sslkey`) | Managed by DBA |

Always connect to a **read replica** for heavy analysis if one exists.

## Environment variables (standard libpq — read automatically by psql and psycopg)

```
PGHOST=db.internal.example.com
PGPORT=5432
PGDATABASE=analytics
PGUSER=analyst_ro
PGPASSWORD=…              # secret – prefer ~/.pgpass
PGSSLMODE=require         # verify-full in production with PGSSLROOTCERT
PGAPPNAME=analysis-adhoc  # shows in pg_stat_activity
DATABASE_URL=postgresql://analyst_ro@db.internal.example.com:5432/analytics   # for SQLAlchemy (no password inline)
```

## Python

```bash
pip install "psycopg[binary]" pandas sqlalchemy
```
```python
import psycopg

# empty conninfo → libpq env vars / ~/.pgpass are used
with psycopg.connect("", options="-c statement_timeout=60000 -c default_transaction_read_only=on") as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT region, SUM(amount) FROM sales.orders WHERE order_date >= %s GROUP BY 1",
                    ("2024-01-01",))
        rows = cur.fetchall()

# pandas via SQLAlchemy
import os, pandas as pd, sqlalchemy as sa
engine = sa.create_engine(os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1))
df = pd.read_sql(sa.text("SELECT * FROM sales.orders WHERE order_date >= :d LIMIT 1000"),
                 engine, params={"d": "2024-01-01"})
```

## CLI

```bash
psql -c "SELECT current_user, version();"
psql -c "\dt sales.*"
psql --csv -c "SELECT region, count(*) FROM sales.orders GROUP BY 1" > out.csv
```

## MCP for agents

Postgres MCP servers with a restricted/read-only mode (e.g. "Postgres MCP Pro");
the original reference Postgres MCP server has been archived. Connect with a
read-only user. **Verify current package name in `mcp/README.md`.**

## Troubleshooting

* `no pg_hba.conf entry` → client IP/SSL not allowed; set `PGSSLMODE=require` or ask DBA.
* `password authentication failed` → check `~/.pgpass` format `host:port:db:user:password`.
* Long-running queries blocking writes → always read-only transactions + `statement_timeout`.
