# Experiment analysis methods

```python
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
```
`df`: one row per randomization unit (user) with `variant` (0/1), outcome `y`,
pre-period covariate `y_pre`.

## Per-user aggregation (SQL)

```sql
WITH assign AS (
  SELECT user_id, variant, MIN(assigned_at) AS assigned_at
  FROM experiment_assignments WHERE experiment_id = 'exp_42' GROUP BY 1, 2
), outcome AS (
  SELECT a.user_id, a.variant,
         COUNT(e.order_id)            AS orders,
         COALESCE(SUM(e.revenue), 0)  AS revenue
  FROM assign a
  LEFT JOIN orders e ON e.user_id = a.user_id
                    AND e.created_at >= a.assigned_at            -- only post-assignment behaviour
                    AND e.created_at <  '<analysis_end>'
  GROUP BY 1, 2
)
SELECT variant, COUNT(*) AS n, AVG(revenue) AS mean, STDDEV_SAMP(revenue) AS sd,
       AVG(CASE WHEN orders > 0 THEN 1.0 ELSE 0 END) AS conv_rate
FROM outcome GROUP BY variant;
```
Users appearing in multiple variants (assignment bugs) → exclude and report the count.

## CUPED (variance reduction with pre-period data)

```python
theta = np.cov(df.y, df.y_pre, ddof=1)[0, 1] / df.y_pre.var(ddof=1)   # pooled across arms
df["y_cuped"] = df.y - theta * (df.y_pre - df.y_pre.mean())
res = stats.ttest_ind(df.y_cuped[df.variant == 1], df.y_cuped[df.variant == 0], equal_var=False)
```
Equivalent and more flexible: regression adjustment
`smf.ols("y ~ variant + y_pre", df).fit(cov_type="HC3")` — the coefficient on
`variant` is the treatment effect. Variance falls by ≈ corr(y, y_pre)².
Covariates must be measured **before** assignment.

## Ratio metrics — delta method

For R = ΣX / ΣY per arm (e.g. revenue per order) with randomization by user:

```python
def ratio_mean_var(x, y):
    """x, y: per-user numerator and denominator arrays. Returns (ratio, var_of_ratio)."""
    n = len(x); mx, my = x.mean(), y.mean()
    vx, vy = x.var(ddof=1), y.var(ddof=1); cxy = np.cov(x, y, ddof=1)[0, 1]
    r = mx / my
    var = (vx / my**2 - 2 * mx * cxy / my**3 + mx**2 * vy / my**4) / n
    return r, var

r_t, v_t = ratio_mean_var(xt, yt); r_c, v_c = ratio_mean_var(xc, yc)
diff = r_t - r_c; se = np.sqrt(v_t + v_c)
ci = diff + np.array([-1.96, 1.96]) * se
```
Relative lift via delta method: var(r_t/r_c) ≈ (r_t/r_c)² · (v_t/r_t² + v_c/r_c²).

## Bootstrap (any metric, heavy tails)

```python
rng = np.random.default_rng(7)
def boot(t, c, stat=np.mean, B=5000):
    reps = [stat(rng.choice(t, len(t))) - stat(rng.choice(c, len(c))) for _ in range(B)]
    return np.percentile(reps, [2.5, 97.5])
```
Resample **users** (the randomization unit), not events.

## Outliers in revenue

Winsorize at a pre-registered percentile computed on pooled data:
`cap = np.percentile(df.revenue, 99); df["rev_w"] = df.revenue.clip(upper=cap)`.
Report capped and uncapped.

## Sequential testing (when you need to monitor)

* **Group sequential** (planned looks, e.g. 25/50/75/100%): O'Brien-Fleming
  alpha spending — strict early boundaries, close to nominal at the end.
  Approximate O'Brien-Fleming z-boundaries for 4 equally spaced looks,
  α = 0.05 two-sided: 4.05, 2.86, 2.34, 2.02. Exact designs: R `gsDesign` / `rpact`.
* **Always-valid inference / mSPRT**: valid at any stopping time; used by
  Optimizely, Statsig, Eppo ("sequential" mode). Wider CIs than fixed-horizon at the end.
* Never: "check every day and stop when p < 0.05" with fixed-horizon p-values.

## Bayesian framing (communicating results)

Beta-binomial for conversion: posterior Beta(1 + conv, 1 + n − conv) per arm;
P(treatment > control) by simulation. Good stakeholder language, but
"probability to be best" is not immune to peeking and depends on the prior —
report expected loss alongside.

```python
a = rng.beta(1 + conv_c, 1 + n_c - conv_c, 200_000); b = rng.beta(1 + conv_t, 1 + n_t - conv_t, 200_000)
p_better = (b > a).mean(); expected_loss = np.maximum(a - b, 0).mean()
```

## Multiple variants

k treatments vs one control: Dunnett's test (`scipy.stats.dunnett`, scipy ≥ 1.11)
or Holm-adjusted pairwise tests; size the experiment for the corrected α.

## Heterogeneous treatment effects

```python
m = smf.ols("y ~ variant * C(platform) + y_pre", df).fit(cov_type="HC3")
```
Pre-register 2–3 segments; everything else is exploratory (FDR-correct).
Causal forests (`econml`, `grf`) for discovery — confirm in a new test.

## Duration & practicalities

* Duration = ceil(n_total / daily eligible traffic), rounded **up to whole weeks**.
* Ramps (1% → 10% → 50%) reduce risk, but analyse only the stable-allocation
  period (or model time) — pooling periods with different splits causes Simpson's paradox.
* Long-term effects: holdout groups, or surrogate metrics validated against long-term outcomes.
