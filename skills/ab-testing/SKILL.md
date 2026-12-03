---
name: ab-testing
description: >-
  Design, size, monitor and analyse A/B tests and online controlled experiments:
  hypothesis and metric selection (primary, secondary, guardrail), unit of
  randomization, minimum detectable effect, power and sample size, duration,
  sample ratio mismatch (SRM) checks, peeking and sequential testing, novelty
  effects, CUPED variance reduction, ratio metrics with the delta method,
  heterogeneous effects and ship/no-ship decisions. Includes a stdlib calculator
  for sample size, proportion and mean tests and SRM. Use when the user mentions
  "A/B test", "experiment", "split test", "control vs treatment", "variant",
  "lift", "how long should the test run", "sample size", "power", "MDE", "is the
  test significant", or "SRM".
---

# A/B testing

Run experiments whose results can be trusted and acted on: decided up front,
checked for validity, analysed once at the planned horizon (or with a valid
sequential method), and turned into a clear decision.

## Project context first

Read `DATA_CONTEXT.md` for metric definitions, the experimentation platform
(Optimizely, Statsig, Eppo, GrowthBook, LaunchDarkly, in-house), event tables
and the assignment/exposure table. If missing, infer from the repo and suggest
`/da-setup`. Many platforms compute results already — reproduce, don't reinvent,
and check their method (fixed-horizon vs. sequential vs. Bayesian).

## Workflow

### 1. Design (before launch) — write a one-page plan
* **Hypothesis**: "Changing X for population P will increase metric M because …"
* **Primary metric** (one), **secondary** metrics, **guardrails** (latency,
  errors, unsubscribe, revenue per user, cancellations) with "do-no-harm" thresholds.
* **Unit of randomization** = unit of analysis where possible (user > session > pageview).
  Randomizing by user but analysing per session needs cluster-robust or delta-method SEs.
* **Exposure/trigger**: analyse only users who could have seen the change
  (triggered analysis) — but assign before trigger to avoid bias.
* **MDE**: smallest effect worth shipping (business value), not "whatever we can detect".
* **Sample size & duration**:
  ```bash
  python3 <this-skill-dir>/scripts/ab_test.py sample-size --baseline 0.10 --mde 0.02            # absolute pp
  python3 <this-skill-dir>/scripts/ab_test.py sample-size --baseline 0.10 --mde 0.10 --relative
  python3 <this-skill-dir>/scripts/ab_test.py sample-size --metric mean --sd 45 --mde 2.5 --daily-traffic 8000
  ```
  Run **full weeks** (min 1–2 business cycles), even if n is reached earlier.
* **Analysis plan**: test, α (0.05 two-sided default), one-sided only if
  pre-registered, multiple-variant correction, segments of interest, stopping rule.

### 2. Launch checks (first 24–48h)
* SRM: `python3 <this-skill-dir>/scripts/ab_test.py srm --counts 50123 49210 [--expected 0.5 0.5]`
  — p < 0.001 ⇒ assignment/logging is broken; **stop and debug, don't analyse**.
* Guardrails not tanking; events firing in both arms; A/A sanity if new setup.

### 3. Analyse (at the planned horizon)
```bash
python3 <this-skill-dir>/scripts/ab_test.py analyze-proportions --control 1000 10000 --treatment 1100 10000
python3 <this-skill-dir>/scripts/ab_test.py analyze-means --control 25.1 40.2 5000 --treatment 26.3 41.0 5000   # mean sd n
```
Report absolute and relative lift with 95% CI, p-value, guardrails, SRM result.
Code for CUPED, delta method, bootstrap and regression adjustment:
[references/analysis-methods.md](references/analysis-methods.md).

### 4. Decide
| Primary metric | Guardrails | Decision |
|----------------|-----------|----------|
| Significant positive, CI lower bound ≥ practical threshold | OK | Ship |
| Significant positive, small effect | OK | Ship if cost of change is low; else iterate |
| Not significant, CI excludes MDE | OK | No meaningful effect — don't ship for metric reasons |
| Not significant, CI wide (includes MDE) | OK | Underpowered — inconclusive; extend only if pre-planned |
| Any | Significant harm | Don't ship / fix and re-test |
| Positive but SRM or bug found | — | Invalid; fix and re-run |

## Rules

* Decide metrics, MDE, sample size and stopping rule **before** launch.
* No peeking with fixed-horizon tests: checking daily and stopping at p < 0.05
  inflates false positives from 5% to ~20–30%. If you must monitor, use a
  sequential method (mSPRT / always-valid CIs, group-sequential alpha spending) —
  see [references/analysis-methods.md](references/analysis-methods.md).
* Always run the SRM check first; never "correct" for SRM by reweighting.
* Ratio metrics (CTR = clicks/pageviews, AOV = revenue/orders) where the
  denominator is not the randomization unit need the **delta method** or bootstrap.
* Heavy-tailed revenue: winsorize/cap at p99 (pre-registered) or use CUPED; report both.
* Segment analyses are exploratory — correct for multiple comparisons and
  confirm in a follow-up test before acting.
* One primary metric; with k variants correct α (Bonferroni/Holm) or use Dunnett.

## Pitfalls

* Novelty/primacy effects: plot daily lift; if it decays, wait or analyse new-user cohort.
* Interference/network effects (marketplaces, social): user-level randomization
  violates SUTVA — consider cluster/geo/switchback designs.
* Carry-over from previous experiments on the same users; overlapping tests on the same surface.
* Bots and internal users in the sample; inconsistent exclusion between arms.
* Survivorship: analysing only users who completed a step that the treatment affects.
* Treating relative lift CI as symmetric — compute it properly (delta method / Fieller) for small baselines.

## Techstack variants

| Stack | How |
|-------|-----|
| SQL | aggregate per user per arm (`GROUP BY variant, user_id`), then per-arm n / sum / sum of squares → feed `ab_test.py analyze-means` |
| Python | `statsmodels` (`proportions_ztest`, `ttest_ind`, power), `scipy.stats`; CUPED via OLS; bootstrap with numpy |
| Platforms | Statsig/Eppo/GrowthBook/Optimizely compute CUPED & sequential stats — export results and verify SRM + metric definitions |
| Excel / BI | fine for reporting results; do not compute p-values from daily cumulative charts |

## References

* [references/analysis-methods.md](references/analysis-methods.md) — CUPED, delta
  method, bootstrap, regression adjustment, sequential testing, Bayesian
  framing, heterogeneous effects, multi-variant corrections.
* `scripts/ab_test.py` — `sample-size`, `analyze-proportions`, `analyze-means`, `srm`
  (pure stdlib: exact Student-t and chi-square tails via incomplete beta/gamma;
  sample sizes use the normal approximation, ~1 user/arm below t-based tools).
