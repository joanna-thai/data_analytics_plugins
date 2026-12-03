# BigQuery

## Auth options (best first)

| Who | Method | Notes |
|-----|--------|-------|
| Human, laptop | Application Default Credentials: `gcloud auth application-default login` | No key file |
| Human acting as SA | `gcloud auth application-default login --impersonate-service-account=sa@proj.iam.gserviceaccount.com` | Scoped, auditable |
| Automation on GCP | Attached service account / Workload Identity (GKE, Cloud Run) | No key file |
| Automation elsewhere | Workload Identity Federation (GitHub OIDC, AWS, Azure) | No long-lived key |
| Legacy | Service-account JSON key via `GOOGLE_APPLICATION_CREDENTIALS` | Avoid; rotate; never commit |

Minimum roles for analysis: `roles/bigquery.jobUser` on the billing project +
`roles/bigquery.dataViewer` on datasets.

## Environment variables

```
GOOGLE_CLOUD_PROJECT=my-billing-project      # project that runs (and pays for) jobs
BIGQUERY_LOCATION=EU                         # dataset location (US, EU, europe-west2 …)
GOOGLE_APPLICATION_CREDENTIALS=/secure/sa.json   # only if using a key file (secret)
```

## Python

```bash
pip install "google-cloud-bigquery[pandas,bqstorage]" db-dtypes
```
```python
import os
from google.cloud import bigquery

client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT"),
                         location=os.getenv("BIGQUERY_LOCATION"))
sql = """
SELECT region, SUM(amount) AS revenue
FROM `my-proj.sales.orders`
WHERE order_date >= @start
GROUP BY region
"""
cfg = bigquery.QueryJobConfig(
    query_parameters=[bigquery.ScalarQueryParameter("start", "DATE", "2024-01-01")],
    maximum_bytes_billed=20 * 10**9,                 # fail instead of scanning > 20 GB
    labels={"team": "analytics", "purpose": "adhoc"},
)
dry = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False,
                                                           query_parameters=cfg.query_parameters))
print(f"Will process {dry.total_bytes_processed/1e9:.2f} GB")
df = client.query(sql, job_config=cfg).to_dataframe()   # uses Storage Read API if installed
```

## CLI

```bash
gcloud auth application-default login
bq query --use_legacy_sql=false --dry_run 'SELECT 1'
bq query --use_legacy_sql=false --maximum_bytes_billed=1000000000 --format=prettyjson 'SELECT 1 AS ok'
bq ls my-proj:sales
```

## MCP for agents

Google's MCP Toolbox for Databases (prebuilt BigQuery tools) or Google's
managed BigQuery MCP server. Authenticate with ADC / a read-only service
account; keep `maximum_bytes_billed` style limits where supported.
**Verify current package name in `mcp/README.md`.**

## Troubleshooting

* `403 Access Denied: … bigquery.jobs.create` → missing `jobUser` on the *billing* project.
* `Not found: Dataset … was not found in location US` → set `location=` to the dataset's region.
* `db-dtypes` import error from `to_dataframe` → `pip install db-dtypes`.
