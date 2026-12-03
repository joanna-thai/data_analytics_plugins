# Amazon Redshift (provisioned & Serverless)

## Auth options (best first)

| Who | Method | Notes |
|-----|--------|-------|
| Human | IAM Identity Center / IdP federation (browser plugin) | `credentials_provider="BrowserIdcAuthPlugin"` etc. |
| Human / automation | IAM temporary credentials (`iam=True`) via AWS profile | No DB password stored |
| Automation without network path | Redshift Data API (`aws redshift-data`, `boto3`) | HTTPS, IAM auth, async |
| Legacy | Database user + password | Store in Secrets Manager |

## Environment variables

```
REDSHIFT_HOST=my-cluster.abc123.eu-west-1.redshift.amazonaws.com   # or <workgroup>.<acct>.<region>.redshift-serverless.amazonaws.com
REDSHIFT_PORT=5439
REDSHIFT_DATABASE=analytics
REDSHIFT_USER=analyst_ro
REDSHIFT_PASSWORD=…                      # secret – only for password auth
REDSHIFT_CLUSTER_ID=my-cluster           # provisioned + IAM
REDSHIFT_WORKGROUP=analytics-wg          # serverless
AWS_PROFILE=analytics
AWS_REGION=eu-west-1
```

## Python

```bash
pip install redshift_connector pandas
```
```python
import os
import redshift_connector

if os.getenv("REDSHIFT_PASSWORD"):
    conn = redshift_connector.connect(
        host=os.environ["REDSHIFT_HOST"], port=int(os.getenv("REDSHIFT_PORT", 5439)),
        database=os.environ["REDSHIFT_DATABASE"], user=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"])
else:  # IAM, temporary credentials from AWS_PROFILE
    conn = redshift_connector.connect(
        iam=True, database=os.environ["REDSHIFT_DATABASE"], db_user=os.getenv("REDSHIFT_USER"),
        cluster_identifier=os.getenv("REDSHIFT_CLUSTER_ID"), profile=os.getenv("AWS_PROFILE"),
        region=os.getenv("AWS_REGION"))
    # Serverless: iam=True, is_serverless=True, serverless_work_group=os.environ["REDSHIFT_WORKGROUP"]

cur = conn.cursor()
cur.execute("SET statement_timeout TO 600000")
cur.execute("SELECT region, SUM(amount) FROM sales.orders WHERE order_date >= %s GROUP BY 1", ("2024-01-01",))
df = cur.fetch_dataframe()
conn.close()
```

## CLI (Data API, no driver or VPC access needed)

```bash
id=$(aws redshift-data execute-statement --workgroup-name "$REDSHIFT_WORKGROUP" \
       --database "$REDSHIFT_DATABASE" --sql "SELECT 1" --query Id --output text)
# provisioned: --cluster-identifier "$REDSHIFT_CLUSTER_ID" --db-user "$REDSHIFT_USER"
aws redshift-data describe-statement --id "$id" --query Status
aws redshift-data get-statement-result --id "$id"
```
`psql` also works (Redshift speaks the Postgres wire protocol): `psql "host=$REDSHIFT_HOST port=5439 dbname=$REDSHIFT_DATABASE user=$REDSHIFT_USER sslmode=require"`.

## MCP for agents

AWS Labs Redshift MCP server (uses AWS credentials/profile, Data API,
read-only by default). **Verify current package name in `mcp/README.md`.**

## Troubleshooting

* Connection timeout → cluster not publicly accessible / security group; use the Data API or a VPN/bastion.
* `permission denied for schema` → grant `USAGE` on schema + `SELECT` on tables to the user's group.
* IAM `GetClusterCredentials` denied → the IAM role needs `redshift:GetClusterCredentials` (provisioned) or `redshift-serverless:GetCredentials`.
