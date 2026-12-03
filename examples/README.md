# Walkthrough: find the planted problems

`data/` holds a synthetic e-commerce dataset made by `make_sample_data.py`. It is seeded,
so the numbers are the same every time.

| File | Grain | Columns |
|---|---|---|
| `orders.csv` | one row per order (or is it?) | order_id, ordered_at (UTC), customer_id, email, region, channel, device, revenue_usd |
| `daily_sessions.csv` | date × region × channel | date, week (W1–W8), region, channel, sessions, orders |

Planted problems for you (and the agent) to find:
1. About 0.5% of order rows are **duplicate loads**, so `order_id` is not unique.
2. About 1% of orders have an **empty channel**.
3. One order has **negative revenue** (a refund mixed into orders).
4. `email` is **PII**. The addresses are fake `@example.com` ones, but treat them as real.
5. In **W8**, conversion on the EMEA paid channels (paid_search and paid_social) fell to
   about 40% of normal. Overall conversion dropped about 8%.

## Steps

Open this repo, or copy `examples/` into a scratch project, with the plugin installed.

```text
/da-setup industry=e-commerce, warehouse=duckdb (local files), BI=excel
/profile-data examples/data/orders.csv
/validate-data examples/data/orders.csv
/investigate-metric "conversion (orders/sessions) fell ~8% in W8 vs W7" using examples/data/daily_sessions.csv
/visualize examples/data/daily_sessions.csv "weekly conversion by region, highlight W8" --tool excel
/write-report the W8 conversion investigation for the e-commerce leadership team
```

Expected outcomes:
- **Profile:** `order_id` is flagged as not unique and `email` as possible PII; ordered_at
  covers 2026-09-01 to 2026-10-26.
- **Validate:** a FAIL verdict with duplicates (critical), empty channel (medium) and
  negative revenue (high). The audit proposes `unique`/`not_null`/range checks.
- **Investigate:** the "is it real?" checks pass, since nothing is missing. Decomposition puts
  about 100% of the drop in EMEA, all of it rate rather than mix. Drilling into EMEA × channel
  shows paid_search and paid_social falling by 60%.
- **Visualize:** an `.xlsx` with a native line chart, created through the excel-reporting skill.

## Run the helper scripts directly (no agent needed)

```bash
python3 skills/exploratory-data-analysis/scripts/profile_data.py examples/data/orders.csv
python3 skills/data-privacy-governance/scripts/pii_scan.py examples/data/orders.csv
python3 skills/metric-investigation/scripts/contribution_analysis.py examples/data/daily_sessions.csv \
  --period-col week --base W7 --compare W8 --numerator orders --denominator sessions --dims region,channel
python3 skills/ab-testing/scripts/ab_test.py sample-size --baseline 0.10 --mde 0.02
python3 skills/data-quality/scripts/dq_check.py --help
```
