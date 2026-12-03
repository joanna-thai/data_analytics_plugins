# Test selection — runnable code

```python
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportions_ztest, proportion_confint
```

## Two independent groups, continuous outcome

```python
a, b = df.loc[df.group == "A", "y"], df.loc[df.group == "B", "y"]
t, p = stats.ttest_ind(a, b, equal_var=False)        # Welch — default, robust to unequal variances

diff = b.mean() - a.mean()
se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
# Welch–Satterthwaite df
dof = se**4 / ((a.var(ddof=1) / len(a))**2 / (len(a) - 1) + (b.var(ddof=1) / len(b))**2 / (len(b) - 1))
ci = diff + np.array([-1, 1]) * stats.t.ppf(0.975, dof) * se

pooled_sd = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
cohens_d = diff / pooled_sd          # 0.2 small, 0.5 medium, 0.8 large (context matters more)
```
scipy ≥ 1.11: `stats.ttest_ind(a, b, equal_var=False).confidence_interval()`.

Non-parametric: `stats.mannwhitneyu(a, b, alternative="two-sided")` — tests
stochastic dominance, not medians; effect size = rank-biserial
`r = 1 - 2*U/(len(a)*len(b))`.

## Paired

```python
stats.ttest_rel(before, after)
stats.wilcoxon(before, after)
```

## Three or more groups

```python
groups = [g["y"].values for _, g in df.groupby("group")]
stats.f_oneway(*groups)              # classic ANOVA (equal variances)
stats.kruskal(*groups)               # non-parametric
# Welch ANOVA + Games-Howell: pingouin.welch_anova / pingouin.pairwise_gameshowell
from statsmodels.stats.multicomp import pairwise_tukeyhsd
print(pairwise_tukeyhsd(df["y"], df["group"]))
```

## Proportions

```python
count = np.array([conv_b, conv_a]); nobs = np.array([n_b, n_a])
z, p = proportions_ztest(count, nobs)
ci_each = proportion_confint(count, nobs, method="wilson")   # Wilson, not normal approx, for small p
# 2x2 small counts
stats.fisher_exact([[conv_a, n_a - conv_a], [conv_b, n_b - conv_b]])
```
Diff CI (Newcombe/Wald): `statsmodels.stats.proportion.confint_proportions_2indep(conv_b, n_b, conv_a, n_a, compare="diff")`.

## Contingency table

```python
ct = pd.crosstab(df.segment, df.churned)
chi2, p, dof, expected = stats.chi2_contingency(ct)
assert (expected >= 5).mean() > 0.8, "too many small expected counts — use Fisher/permutation"
cramers_v = np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
```

## Correlation

```python
stats.pearsonr(x, y)    # linear, sensitive to outliers
stats.spearmanr(x, y)   # monotonic, rank-based — default for skewed business data
```
Always plot it; one outlier can create or destroy r.

## Assumption checks

```python
stats.shapiro(sample[:5000])     # normality; with large n trivially rejects — prefer Q-Q plot
stats.levene(a, b)               # equal variances (but just use Welch)
sm.qqplot(resid, line="45")
```
CLT: means of samples with n ≳ 30–50 per group are ~normal unless very skewed;
for heavy tails (revenue) bootstrap instead.

## Bootstrap CI (any statistic)

```python
rng = np.random.default_rng(0)
def boot_diff(a, b, stat=np.mean, n_boot=10_000):
    a, b = np.asarray(a), np.asarray(b)
    reps = np.array([stat(rng.choice(b, len(b))) - stat(rng.choice(a, len(a))) for _ in range(n_boot)])
    return np.percentile(reps, [2.5, 97.5])
# scipy: stats.bootstrap((a, b), lambda x, y: np.median(y) - np.median(x), vectorized=False)
```
Resample the **unit of independence** (users, not events).

## Multiple comparisons

```python
reject, p_adj, _, _ = multipletests(pvals, alpha=0.05, method="holm")      # FWER
reject, p_adj, _, _ = multipletests(pvals, alpha=0.05, method="fdr_bh")    # FDR
```

## Regression

```python
m = smf.ols("revenue ~ C(plan) + tenure_months + np.log1p(seats)", data=df).fit(cov_type="HC3")
print(m.summary())          # coef = change in y per unit x holding others constant (association)
# clustered SEs (e.g. repeated obs per account):
m = smf.ols("y ~ x + C(month)", data=df).fit(cov_type="cluster", cov_kwds={"groups": df["account_id"]})

lg = smf.logit("churned ~ C(plan) + tenure_months", data=df).fit()
np.exp(lg.params)           # odds ratios
lg.get_margeff().summary()  # average marginal effects — easier to explain (pp change in probability)

from statsmodels.stats.outliers_influence import variance_inflation_factor
X = sm.add_constant(df[["x1", "x2", "x3"]])
vif = {c: variance_inflation_factor(X.values, i) for i, c in enumerate(X.columns)}
```
Interpretation crib:
* log(y) ~ x: 100·(e^β − 1)% change in y per unit x.
* y ~ log(x): β/100 change in y per 1% change in x.
* log(y) ~ log(x): elasticity — β% change in y per 1% change in x.
* Check residuals vs fitted (non-linearity, heteroscedasticity) and influential points (Cook's distance).

## Power / sample size (observational comparisons)

```python
from statsmodels.stats.power import TTestIndPower, NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize
TTestIndPower().solve_power(effect_size=0.2, alpha=0.05, power=0.8)          # n per group ≈ 394
NormalIndPower().solve_power(proportion_effectsize(0.12, 0.10), alpha=0.05, power=0.8)
```

## Survival

```python
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import logrank_test
```
Use when the outcome is *time until* churn/conversion and some subjects haven't
had the event yet (censoring) — never just average observed durations.
