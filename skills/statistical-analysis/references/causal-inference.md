# Causal inference primer (observational data)

Use when the question is "did X cause Y?" and X was **not** randomly assigned.
If you can randomize, run an experiment instead (see the `ab-testing` skill).

## Start with a causal diagram

Draw the DAG (treatment → outcome, plus common causes). Then:
* **Confounder** (causes both X and Y) → adjust for it.
* **Mediator** (X → M → Y) → do *not* adjust if you want the total effect.
* **Collider** (X → C ← Y) → do *not* adjust; conditioning creates spurious association.
State the identifying assumption of whichever method you use and argue why it
plausibly holds. Tools: `dowhy` (DAG + estimation + refutation), DAGitty.

## Method chooser

| Situation | Method | Key assumption |
|-----------|--------|----------------|
| Treated and control groups observed before & after a change | Difference-in-differences | Parallel trends absent treatment |
| Treatment assigned by a threshold on a running variable (score ≥ 600, age ≥ 65) | Regression discontinuity | No manipulation at the cutoff; continuity of other factors |
| One (or few) treated units, many untreated units, long pre-period (a region launch) | Synthetic control | Weighted controls reproduce pre-period trajectory |
| Treatment depends on observed covariates | Propensity score matching / IPW / doubly robust | No unmeasured confounding (strong!) + overlap |
| A variable shifts treatment but affects Y only through treatment | Instrumental variables | Relevance + exclusion restriction |
| Single time series, intervention at a known date | Interrupted time series / Bayesian structural time series (CausalImpact) | Pre-period model would have continued |

## Difference-in-differences

```python
import statsmodels.formula.api as smf
# panel: unit, period, y, treated (group indicator), post (after change)
m = smf.ols("y ~ treated * post + C(unit) + C(period)", data=panel) \
       .fit(cov_type="cluster", cov_kwds={"groups": panel["unit"]})
effect = m.params["treated:post"]
```
* Plot group means over time; check pre-trends (event-study with leads/lags).
* Staggered rollouts with two-way fixed effects are biased when effects vary
  over time — use Callaway-Sant'Anna (`differences` / `csdid`) or Sun-Abraham.
* Cluster SEs at the level treatment was assigned.

## Regression discontinuity

```python
bw = 50   # bandwidth around cutoff; check sensitivity (rdrobust picks optimally)
d = df[(df.score >= cutoff - bw) & (df.score < cutoff + bw)].assign(
    c=lambda x: x.score - cutoff, above=lambda x: (x.score >= cutoff).astype(int))
m = smf.ols("y ~ above * c", data=d).fit(cov_type="HC3")
effect = m.params["above"]    # local effect at the cutoff only
```
Check density of the running variable at the cutoff (McCrary test) and balance
of covariates. Python/R: `rdrobust`, `rddensity`.

## Synthetic control

Build weights on donor units (non-negative, sum to 1) to match the treated
unit's pre-period outcome; effect = treated − synthetic post-period.
Inference by placebo tests (apply to each donor; is the treated gap extreme?).
Python: `pysyncon`, `SparseSC`; R: `Synth`, `augsynth`. Also `CausalImpact`
(`tfcausalimpact` / `pycausalimpact`) for BSTS-based counterfactuals.

## Propensity scores / IPW / doubly robust

```python
from sklearn.linear_model import LogisticRegression
import numpy as np
X = df[covariates]; t = df["treated"]; y = df["y"]
ps = LogisticRegression(max_iter=1000).fit(X, t).predict_proba(X)[:, 1]
ps = np.clip(ps, 0.01, 0.99)                     # trim extreme weights; check overlap histograms
w = np.where(t == 1, 1 / ps, 1 / (1 - ps))
ate = np.average(y[t == 1], weights=w[t == 1]) - np.average(y[t == 0], weights=w[t == 0])
```
* Check **covariate balance** after weighting/matching (standardized mean diff < 0.1).
* Bootstrap the whole pipeline for CIs.
* Prefer doubly robust / double ML (`econml`, `DoubleML`) — consistent if either
  the outcome or propensity model is right.
* Biggest risk: unmeasured confounding. Run a sensitivity analysis (E-value,
  `dowhy` refuters) and say so in the write-up.

## Instrumental variables

```python
from linearmodels.iv import IV2SLS
m = IV2SLS.from_formula("y ~ 1 + controls + [treatment ~ instrument]", data=df).fit(cov_type="robust")
```
First-stage F > 10 (weak instruments bias toward OLS). Exclusion restriction
is untestable — argue it.

## Reporting causal claims

* Name the method and its assumption in plain language.
* Show the evidence the assumption holds (pre-trends plot, balance table, density test).
* Give the effect with CI and the population it applies to (ATE, ATT, local effect at cutoff).
* Include at least one robustness check (different bandwidth, controls, placebo outcome/date).
