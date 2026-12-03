---
name: statistical-analysis
description: >-
  Choose and run the right statistical method and interpret it correctly:
  hypothesis tests (t-test, Mann-Whitney, chi-square, Fisher, ANOVA, Kruskal-
  Wallis, paired tests), confidence intervals, effect sizes, multiple-comparison
  correction, correlation, OLS/logistic regression interpretation, bootstrap,
  Simpson's paradox and causal inference (difference-in-differences, regression
  discontinuity, synthetic control, propensity scores). Use when the user asks
  "is this difference significant", "which test should I use", "p-value",
  "confidence interval", "correlation", "regression", "drivers of", "does X cause
  Y", "statistically meaningful", or needs rigorous inference beyond descriptive
  stats. For controlled experiments use the ab-testing skill.
---

# Statistical analysis

Answer "is this real, how big is it, and how sure are we?" with the simplest
valid method, reported as an effect size with uncertainty.

## Project context first

Read `DATA_CONTEXT.md` for the Python stack (scipy/statsmodels available? R?),
metric definitions and grain. If missing, infer from the repo and suggest
`/da-setup`. If data lives in a warehouse, aggregate there and pull only the
summary or a sample needed for the test.

## Workflow

1. **State the question precisely**: population, unit of analysis, outcome,
   comparison, and the decision it informs. Write H0/H1 and α (default 0.05)
   *before* looking at results.
2. **Check the design**: observational or randomized? Independent or paired /
   clustered observations (users with many sessions ⇒ cluster at user level)?
   If observational and the question is causal → [references/causal-inference.md](references/causal-inference.md).
3. **Describe first**: n per group, means/medians, SDs, distribution shape, outliers.
4. **Pick the method** with the decision table below / [references/test-selection.md](references/test-selection.md).
5. **Check assumptions** (independence, distribution/sample size, equal variance,
   expected cell counts ≥ 5, linearity, multicollinearity). If violated, switch
   method (Welch, non-parametric, bootstrap, robust SEs) — don't just note it.
6. **Compute effect size + 95% CI**, then the p-value. Correct for multiple
   comparisons if testing many hypotheses.
7. **Interpret for the decision**: practical significance vs. statistical
   significance, direction, magnitude in business units, caveats.

## Decision table

| Outcome | Groups / design | Default test | Non-parametric / robust alternative | Effect size |
|---------|-----------------|--------------|-------------------------------------|-------------|
| Continuous | 2 independent | Welch's t-test | Mann-Whitney U; bootstrap CI of difference | mean diff, Cohen's d / Hedges' g |
| Continuous | 2 paired | paired t-test | Wilcoxon signed-rank | mean of differences, d_z |
| Continuous | ≥3 independent | Welch ANOVA (or one-way ANOVA) + Games-Howell / Tukey | Kruskal-Wallis + Dunn | η², ω² |
| Continuous | repeated measures | mixed model / RM-ANOVA | Friedman | — |
| Binary | 2 independent | two-proportion z-test / chi-square | Fisher's exact (small counts) | diff in proportions, relative lift, odds ratio |
| Binary | 2 paired | McNemar | — | — |
| Categorical | r × c | chi-square of independence | Fisher-Freeman-Halton / permutation | Cramér's V |
| Count / rate | 2 groups | Poisson / negative-binomial rate ratio | bootstrap | rate ratio |
| Association | 2 continuous | Pearson r | Spearman ρ / Kendall τ | r, ρ |
| Outcome ~ many drivers | — | OLS (continuous), logistic (binary), Poisson/NB (counts) | robust (HC3) / clustered SEs; quantile regression | coefficients, marginal effects |
| Time-to-event | — | Kaplan-Meier + log-rank, Cox PH | — | hazard ratio |

## Reporting template

> Customers on plan B spent **$4.20 more per month** (95% CI $1.10–$7.30;
> Welch t = 2.66, p = 0.008; n = 1,204 vs 1,187; Cohen's d = 0.11 — small).
> This is observational: plan B customers were also older on average, so the
> difference is not necessarily caused by the plan.

## Rules

* Lead with effect size and CI; p-values alone are not findings.
* "Not significant" ≠ "no effect" — report the CI and whether it rules out
  effects that matter (equivalence / minimum detectable effect).
* Analyse at the unit of randomization/independence; sessions within users are
  not independent (cluster-robust SEs or aggregate to user).
* Multiple comparisons: Holm (FWER) for a handful of confirmatory tests,
  Benjamini-Hochberg (FDR) for many exploratory ones. Say which.
* Pre-specify hypotheses; label post-hoc findings as exploratory.
* With huge n everything is significant — judge practical significance.
* Correlation ≠ causation; regression coefficients are associations unless the
  design supports causal claims.

## Pitfalls

* Simpson's paradox: an aggregate trend reverses within every segment because
  segment mix differs. Always check the key segments (and see
  [references/causal-inference.md](references/causal-inference.md) on confounding).
* Testing means of heavy-tailed data (revenue): use bootstrap, trimmed means, or
  log-transform with care (interpret as ratios); report medians too.
* Percent-of-percent confusion: 10% → 12% is **+2 pp** absolute, **+20%** relative.
* Regression: omitted-variable bias, collinearity (check VIF > 5–10), including
  post-treatment variables (mediators/colliders) as controls, extrapolation.
* Regression to the mean when selecting groups by extreme prior values.
* Survivorship bias (only analysing customers who stayed).

## Techstack variants

| Stack | Tools |
|-------|-------|
| Python | `scipy.stats` (tests), `statsmodels` (regression with formulas, robust SEs, multipletests, power), `pingouin` (tidy test output with effect sizes), `scikit-posthocs`; `lifelines` for survival |
| R | `t.test`, `wilcox.test`, `chisq.test`, `lm`/`glm`, `sandwich`/`lmtest`, `emmeans`, `survival` |
| SQL | compute group n/mean/var in SQL, test in Python; Snowflake/BigQuery have `CORR`, `REGR_SLOPE`, `STDDEV_SAMP`; BigQuery ML `LINEAR_REG` / `LOGISTIC_REG` |
| Excel | `T.TEST`, `CHISQ.TEST`, `CORREL`, Data Analysis ToolPak regression — fine for quick checks; document the formula |

## References

* [references/test-selection.md](references/test-selection.md) — runnable scipy /
  statsmodels code for each test, assumptions checks, effect sizes, bootstrap,
  multiple-comparison correction, regression interpretation.
* [references/causal-inference.md](references/causal-inference.md) — DiD, RDD,
  synthetic control, propensity scores / IPW, instrumental variables; open for
  "did X cause Y" with observational data.
