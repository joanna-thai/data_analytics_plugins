---
name: metric-investigation
description: >-
  Run a structured root-cause deep dive when a KPI or metric moves unexpectedly:
  first confirm the change is real (data freshness, pipeline/tracking changes,
  definition changes, seasonality, calendar and holiday effects), then decompose
  it with driver trees, mix-vs-rate decomposition and segment contribution
  analysis, sweep dimensions ranked by contribution, check external factors,
  keep a hypothesis log and write a clear findings summary. Includes a script for
  period-over-period contribution and mix/rate analysis from a CSV. Use when the
  user asks "why did X drop/spike", "what's driving the change in revenue /
  conversion / churn", "investigate this anomaly", "explain the variance vs last
  week / budget / forecast", or asks for a root cause analysis (RCA) of a metric.
---

# Metric investigation

Explain *why* a metric moved, with evidence, in a way a stakeholder can act on —
and say clearly when the "movement" is a data artefact or normal noise.

## Project context first

Read `DATA_CONTEXT.md` for the metric's definition, source table, time zone,
fiscal calendar and **Known gotchas** (late data, duplicates, partition filters).
If the metric isn't defined there, write a quick spec with the `metrics-and-kpis`
skill before investigating — you cannot explain a number whose definition is
unclear. Missing context file → suggest `/da-setup`.

## Workflow

### 1. Frame the question (2 minutes, but don't skip)
Write down: metric + exact definition, the two periods compared (or actual vs
target/forecast), the size of the move (absolute and %), who noticed and where
(dashboard name — dashboards can have their own filters).

### 2. Is the change real? — rule out artefacts first
Check in this order; stop and report if one explains it:

| Check | How |
|-------|-----|
| Data freshness / completeness | max(event_ts) and row counts per day vs normal; is the latest period partial? |
| Pipeline / ETL incidents | failed or re-run jobs, dbt test failures, backfills, schema changes in the period |
| Tracking / instrumentation | app/web release notes, tag-manager changes, event volume by platform/app version |
| Definition or filter change | git log of the model/measure, dashboard filter edits, new exclusions |
| Duplicates / fan-out | uniqueness of the grain key in the period |
| Calendar effects | weekday mix, holidays, month length, paydays, DST, fiscal vs calendar |
| Seasonality / normal variance | same period last year; is the move outside the usual range (e.g. > 2–3σ of weekly changes, or outside a seasonal-naive forecast interval)? |

### 3. Decompose the metric
* **Driver tree**: split the metric into components (see `metrics-and-kpis`):
  `Revenue = Traffic × Conversion × AOV`. Compute each component for both
  periods — the change localises to one or two branches. For a product
  `Y = A × B × C`, log-change contributions are additive:
  `ln(Y1/Y0) = ln(A1/A0) + ln(B1/B0) + ln(C1/C0)`.
* **Ratio metrics → mix vs rate**: a conversion rate can fall because every
  segment got worse (*rate*) or because traffic shifted to low-converting
  segments (*mix*). Use the decomposition below.
* **Additive metrics → contribution**: which segments' changes sum to the total.

### 4. Dimension sweep
Slice by every plausible dimension and rank by how *concentrated* the change is:

```bash
python3 <this-skill-dir>/scripts/contribution_analysis.py data.csv \
  --period-col week --base 2026-W46 --compare 2026-W47 \
  --numerator orders --denominator sessions          # or --metric revenue
```

Prepare `data.csv` with one aggregated query: `GROUP BY period, dim1, dim2, …`
returning the metric (or numerator and denominator). Default dimensions to try:
platform/device, app version, country/region, channel/campaign, new vs
returning, customer segment/plan, product/category, payment method,
browser, store/warehouse, cohort. A dimension where one segment explains most of
the movement (high concentration) is where to drill next — then repeat the sweep
*within* that segment (2nd level), but stop at ~3 levels to avoid fishing.

### 5. External and internal events
Releases, experiments (check the experiment platform for ramps), pricing or
promo changes, marketing spend shifts, outages, competitor moves, news,
weather, regulation, supply/stock-outs. Line the timing up with a daily series
— a step change on a specific date points to an event; a gradual drift to
mix or behaviour.

### 6. Hypothesis log
Keep a table as you go — it prevents circular investigation and becomes the appendix:

| # | Hypothesis | Evidence for | Evidence against | Status |
|---|-----------|--------------|------------------|--------|
| 1 | iOS release 5.2 broke checkout tracking | drop only on iOS ≥5.2 from Nov 18 | server-side orders flat | **Confirmed (artefact)** |

### 7. Quantify and write up
Lead with the answer (pyramid principle), then evidence. Template:

> **What happened:** Conversion fell 0.8pp (3.1% → 2.3%) week of Nov 17.
> **Why:** ~75% is a rate drop on iOS app ≥5.2 (checkout error rate 4× normal since release on Nov 18);
> ~20% is mix — paid social traffic (low-converting) grew from 12% to 19% of sessions.
> **Not the cause:** data freshness, pricing, Android/web (flat).
> **Confidence:** high for iOS (timing + segment isolation + error logs); medium for mix.
> **Recommended action:** hotfix 5.2.1; re-evaluate paid-social targeting.
> **Open questions / next steps:** …

Quantify each driver's share of the change; the shares should roughly sum to 100%.
Use the `analysis-reporting` skill for the full stakeholder write-up, and
delegate long sweeps to the `metric-investigator` agent if available.

## Mix vs rate decomposition

For ratio `R = Σn / Σd` with segment weights `w_i = d_i / Σd` and rates `r_i = n_i / d_i`:

```
ΔR = Σ_i (w1_i − w0_i)·(r̄_i − R̄)   ← mix effect   (r̄_i = (r0_i + r1_i)/2, R̄ = (R0 + R1)/2)
   + Σ_i (r1_i − r0_i)·w̄_i          ← rate effect  (w̄_i = (w0_i + w1_i)/2)
```

This symmetric form is exact (no residual). The simpler "hold base weights"
version (`Σ (w1−w0)·r0 + Σ w1·(r1−r0)`) is also exact but asymmetric — results
depend on which period is base. Mix effects differ by dimension: run per dimension.

## Rules

* Rule out data problems **before** building a business narrative.
* Compare like with like: same weekday mix, complete periods, same definition.
* Always pair relative changes with absolute volumes; small segments swing wildly.
* Distinguish *contribution* (accounting) from *cause* (needs timing, mechanism,
  and ideally a counterfactual — experiment, holdout, or diff-in-diff).
* Report what you ruled out; it is as valuable as what you found.
* State confidence and what evidence would change your mind.

## Pitfalls

* **Simpson's paradox** — aggregate falls while every segment rises (pure mix).
* **Regression to the mean** — investigating only extreme weeks guarantees "recovery".
* **Multiple comparisons** — slicing 30 dimensions will surface spurious segments;
  prefer segments with both large contribution and a plausible mechanism.
* **Denominator changes** — "active users" redefined, bot filtering changed.
* **Partial periods** and late-arriving data (refunds, claims, attribution).
* **Survivorship** — cohorts filtered on later behaviour.

## Techstack variants

* **SQL** — build the sweep input with one query, e.g.
  `SELECT period, platform, country, channel, SUM(orders) AS orders, SUM(sessions) AS sessions FROM … GROUP BY ALL`
  (`GROUP BY ALL` exists in Snowflake, Databricks, DuckDB, BigQuery; otherwise list columns).
  Use `GROUPING SETS` / `CUBE` to get every dimension in one scan.
* **Python** — `contribution_analysis.py` is stdlib-only; in pandas, the same is a
  `groupby([period, dim]).sum()` then pivot on period.
* **Power BI** — Decomposition tree / Key influencers visuals are good for
  exploration, but compute mix/rate explicitly before presenting.
* **Anomaly baselines** — seasonal-naive (same weekday last week/year), STL
  residuals or forecast intervals; see `time-series-forecasting` if present.

## References

* [references/investigation-checklist.md](references/investigation-checklist.md) — open for the
  detailed artefact checklist, SQL snippets for freshness/duplicate checks and a
  sweep query template.
* `skills/metrics-and-kpis/SKILL.md` — driver trees and metric specs.
