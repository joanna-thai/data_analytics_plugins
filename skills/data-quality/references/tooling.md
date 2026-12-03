# DQ tooling examples

## dbt (schema.yml)

```yaml
models:
  - name: fct_orders
    config:
      contract: {enforced: true}          # column names/types enforced at build
    columns:
      - name: order_id
        data_type: varchar
        data_tests: [unique, not_null]     # `tests:` on dbt < 1.8
      - name: customer_id
        data_type: varchar
        data_tests:
          - relationships: {to: ref('dim_customers'), field: customer_id}
      - name: status
        data_type: varchar
        data_tests:
          - accepted_values: {values: [placed, shipped, returned, cancelled]}
      - name: amount
        data_type: number
        data_tests:
          - dbt_utils.accepted_range: {min_value: 0, inclusive: true}
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns: [order_id, line_number]
          config: {severity: warn, warn_if: ">0", error_if: ">100"}

sources:
  - name: shop
    freshness:
      warn_after: {count: 12, period: hour}
      error_after: {count: 24, period: hour}
    loaded_at_field: _loaded_at
    tables: [{name: orders}]
```
Run: `dbt build --select fct_orders` (builds + tests), `dbt source freshness`.
Singular test = a `.sql` file in `tests/` returning failing rows.
Packages: `dbt-labs/dbt_utils`, `metaplane/dbt_expectations` (maintained fork of calogica's).

## pandera (pandas or polars)

```python
import pandera.pandas as pa   # pandera >= 0.24; older: `import pandera as pa`
from pandera import Column, Check

schema = pa.DataFrameSchema(
    {
        "order_id": Column(str, unique=True, nullable=False),
        "amount": Column(float, Check.ge(0)),
        "status": Column(str, Check.isin(["placed", "shipped", "returned", "cancelled"])),
        "email": Column(str, Check.str_matches(r"^[^@]+@[^@]+\.[^@]+$"), nullable=True),
    },
    checks=Check(lambda df: (df["shipped_at"] >= df["created_at"]) | df["shipped_at"].isna()),
    strict=False,
)
validated = schema.validate(df, lazy=True)   # lazy=True collects all failures (SchemaErrors)
```

## Great Expectations (GX Core 1.x)

```python
import great_expectations as gx
context = gx.get_context()
batch = (context.data_sources.add_pandas("p")
         .add_dataframe_asset("orders")
         .add_batch_definition_whole_dataframe("all")
         .get_batch(batch_parameters={"dataframe": df}))
suite = context.suites.add(gx.ExpectationSuite(name="orders"))
suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="order_id"))
suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount", min_value=0))
print(batch.validate(suite).success)
```
API changed substantially between 0.x and 1.x — check the installed version.

## Soda Core (SodaCL)

```yaml
# checks.yml
checks for fct_orders:
  - row_count > 0
  - missing_count(order_id) = 0
  - duplicate_count(order_id) = 0
  - invalid_count(status) = 0:
      valid values: [placed, shipped, returned, cancelled]
  - freshness(_loaded_at) < 1d
  - anomaly detection for row_count     # needs Soda Cloud
```
`soda scan -d my_datasource -c configuration.yml checks.yml`

## Warehouse-native

* **Databricks DLT / Lakeflow pipelines:**
  ```python
  @dlt.table
  @dlt.expect_or_drop("valid_amount", "amount >= 0")
  @dlt.expect_or_fail("pk_not_null", "order_id IS NOT NULL")
  def orders_clean(): return dlt.read("orders_raw")
  ```
  Lakehouse Monitoring for drift/profile metrics on Unity Catalog tables.
* **Snowflake Data Metric Functions:**
  ```sql
  ALTER TABLE orders SET DATA_METRIC_SCHEDULE = 'USING CRON 0 6 * * * UTC';
  ALTER TABLE orders ADD DATA METRIC FUNCTION SNOWFLAKE.CORE.NULL_COUNT ON (customer_id);
  ALTER TABLE orders ADD DATA METRIC FUNCTION SNOWFLAKE.CORE.DUPLICATE_COUNT ON (order_id);
  -- results: SNOWFLAKE.LOCAL.DATA_QUALITY_MONITORING_RESULTS
  ```
* **BigQuery:** Dataplex Universal Catalog data quality scans (rules: NOT NULL, RANGE, SET, REGEX, UNIQUENESS, SQL row/aggregate).

## Alerting pattern

Persist results → alert on status transitions (pass→fail) → route to the owner
(Slack/Teams/email/PagerDuty via orchestrator callbacks: Airflow `on_failure_callback`,
Dagster asset checks, Prefect automations).
