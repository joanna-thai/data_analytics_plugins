# ClickHouse (Cloud & self-hosted)

## Environment variables

```
CLICKHOUSE_HOST=abc123.eu-west-1.aws.clickhouse.cloud
CLICKHOUSE_PORT=8443            # HTTPS; 9440 native secure
CLICKHOUSE_USER=analyst_ro
CLICKHOUSE_PASSWORD=…           # secret
CLICKHOUSE_DATABASE=analytics
CLICKHOUSE_SECURE=true
```

Create a read-only user: settings profile with `readonly = 1`, plus quotas
(`max_execution_time`, `max_bytes_to_read`, `max_result_rows`).

## Python

```bash
pip install clickhouse-connect pandas
```
```python
import os, clickhouse_connect

client = clickhouse_connect.get_client(
    host=os.environ["CLICKHOUSE_HOST"], port=int(os.getenv("CLICKHOUSE_PORT", 8443)),
    username=os.getenv("CLICKHOUSE_USER", "default"), password=os.getenv("CLICKHOUSE_PASSWORD", ""),
    database=os.getenv("CLICKHOUSE_DATABASE", "default"),
    secure=os.getenv("CLICKHOUSE_SECURE", "true").lower() == "true",
    settings={"max_execution_time": 600, "readonly": 1, "log_comment": "analysis:adhoc"},
)
df = client.query_df("SELECT region, sum(amount) AS revenue FROM orders "
                     "WHERE order_date >= {start:Date} GROUP BY region",
                     parameters={"start": "2024-01-01"})
```

## CLI

```bash
clickhouse client --host "$CLICKHOUSE_HOST" --secure --user "$CLICKHOUSE_USER" \
  --password "$CLICKHOUSE_PASSWORD" --query "SELECT 1"
```
(Prefer `--ask-password` interactively so the password isn't in shell history.)

## MCP for agents

ClickHouse's official MCP server (read-only queries, schema listing).
**Verify current package name in `mcp/README.md`.**

## Notes

* ClickHouse SQL differs: `toStartOfMonth(d)`, `dateDiff('day', a, b)`, `uniq()` (approx) vs `uniqExact()`, `argMax(col, ts)` for latest-row dedupe, `FINAL` on ReplacingMergeTree tables to collapse duplicates.
