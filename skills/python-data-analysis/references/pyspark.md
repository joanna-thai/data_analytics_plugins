# PySpark reference (Spark 3.5 / 4.x, Databricks)

Spark is lazy and distributed. Think in **narrow vs wide** transformations:
every `groupBy`, `join`, `distinct`, `orderBy`, window shuffles data.

## Load

```python
from pyspark.sql import SparkSession, functions as F, Window as W

spark = SparkSession.builder.getOrCreate()       # on Databricks `spark` already exists

orders = (
    spark.read.table("main.sales.orders")                     # Unity Catalog 3-level name
         .select("order_id", "customer_id", "order_ts", "amount", "status")
         .where(F.col("order_date") >= "2024-06-01")          # partition / clustering pruning
)
csv = spark.read.option("header", True).schema("order_id STRING, amount DECIMAL(18,2)").csv("/Volumes/main/raw/files/orders.csv")
```

## Pipeline style

```python
monthly = (
    orders
    .where(F.col("status") != "cancelled")
    .withColumn("order_month",
                F.date_trunc("month", F.from_utc_timestamp("order_ts", "Europe/London")))
    .groupBy("order_month", "customer_id")
    .agg(F.sum("amount").alias("revenue"), F.countDistinct("order_id").alias("orders"))
)
monthly.write.mode("overwrite").saveAsTable("main.analytics.monthly_revenue")
```

## Equivalence table

| Operation | PySpark |
|-----------|---------|
| Filter | `df.where(F.col("x") > 0)` |
| New column | `df.withColumn("y", F.col("x") * 2)` (many: `withColumns({...})`) |
| Conditional | `F.when(c1, v1).when(c2, v2).otherwise(v3)` |
| Group + agg | `df.groupBy("g").agg(F.countDistinct("id").alias("n"), F.sum("x"))` |
| Window rank | `F.row_number().over(W.partitionBy("g").orderBy(F.desc("x")))` |
| Running total | `F.sum("x").over(W.partitionBy("g").orderBy("t").rowsBetween(W.unboundedPreceding, W.currentRow))` |
| Lag | `F.lag("x").over(W.partitionBy("g").orderBy("t"))` |
| Join | `a.join(F.broadcast(b), on="k", how="left")` |
| Dedupe latest | rank with `row_number()` then `.where("rn = 1")` |
| Pivot | `df.groupBy("r").pivot("c", ["web", "store"]).sum("x")` (list values = no extra pass) |
| Unpivot | `df.unpivot("id", ["a", "b"], "metric", "value")` (3.4+) |
| Explode | `df.select("id", F.explode("items").alias("item"))` |
| Date trunc | `F.date_trunc("month", "t")` |
| SQL | `spark.sql("SELECT ... FROM {df}", df=df)` (3.4+) |
| To pandas | `df.limit(100_000).toPandas()` (Arrow enabled by default on Databricks) |

## Performance rules

* Never `collect()` / `toPandas()` large data — aggregate first.
* Filter and select before joins; broadcast small dimensions (< ~100 MB).
* Avoid Python UDFs; use built-in functions, or `pandas_udf` (vectorised) if needed.
* `cache()` only DataFrames reused multiple times, and `unpersist()` after.
* Check skew: `df.groupBy("k").count().orderBy(F.desc("count")).show(10)`; AQE
  handles most skew joins (`spark.sql.adaptive.skewJoin.enabled`, default on).
* Write Delta, compact small files (`OPTIMIZE`), cluster by common filters.
* `df.explain("formatted")` shows the plan; Spark UI shows spills and skewed tasks.
* pandas API on Spark (`import pyspark.pandas as ps`) eases porting but
  inherits Spark costs — know when operations shuffle.
