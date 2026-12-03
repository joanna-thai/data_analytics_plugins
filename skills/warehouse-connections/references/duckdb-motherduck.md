# DuckDB & MotherDuck

DuckDB needs no server: it runs in-process over local files (`.duckdb`, Parquet,
CSV, JSON, Excel) and remote object storage. MotherDuck is the managed cloud
service for DuckDB.

## Environment variables

```
DUCKDB_PATH=data/analysis.duckdb     # local database file (optional; default in-memory)
MOTHERDUCK_TOKEN=…                   # secret – MotherDuck service/read-scaling token
AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_REGION   # for S3 via httpfs (secret) – or use credential chain
```

## Python

```bash
pip install duckdb
```
```python
import os, duckdb

con = duckdb.connect(os.getenv("DUCKDB_PATH", ":memory:"), read_only=False)
con.sql("SELECT 42 AS ok").show()

# Cloud object storage with the AWS credential chain (no keys in code)
con.sql("INSTALL httpfs; LOAD httpfs;")
con.sql("CREATE SECRET (TYPE s3, PROVIDER credential_chain);")
df = con.sql("SELECT COUNT(*) FROM read_parquet('s3://bucket/events/*.parquet')").df()

# MotherDuck (token read from MOTHERDUCK_TOKEN)
md = duckdb.connect("md:my_db")
```

Open an existing file read-only when only analysing: `duckdb.connect(path, read_only=True)`
(also allows several readers at once).

## CLI

```bash
brew install duckdb      # or download the binary
duckdb data/analysis.duckdb -c "SELECT 42"
duckdb -c "SUMMARIZE SELECT * FROM 'data/raw/orders.parquet'"
duckdb -readonly data/analysis.duckdb
```

## MCP for agents

MotherDuck's MCP server works for both local DuckDB files and MotherDuck, with
a read-only flag. **Verify current package name in `mcp/README.md`.**

## Troubleshooting

* `Could not set lock on file` → another process holds a write connection; open `read_only=True` or close the other process.
* Out of memory → `SET memory_limit='…'; SET temp_directory='…'` to allow spilling.
