# Model evaluation

## Metrics by problem type

| Problem | Primary metrics | Notes |
|---------|-----------------|-------|
| Binary, balanced | ROC-AUC, log loss, F1 at threshold | AUC = ranking quality, threshold-free |
| Binary, imbalanced (< ~10% positive) | PR-AUC (average precision), precision@k, recall at fixed precision | Baseline PR-AUC = prevalence |
| Probabilities used for decisions | Brier score, calibration curve, log loss | Calibrate before computing expected value |
| Multiclass | macro-F1 (rare classes matter), weighted-F1, top-k accuracy, confusion matrix | |
| Regression | MAE (robust, interpretable), RMSE (penalises large errors), MAPE only if y ≫ 0 | Report vs. baseline (mean/median/last value) |
| Ranking / targeting | precision@k, lift/gain charts, NDCG | Matches "contact top N" decisions |
| Count | Poisson deviance, MAE | |

## Threshold selection

```python
import numpy as np, pandas as pd
from sklearn.metrics import precision_recall_curve
prec, rec, thr = precision_recall_curve(y_val, p_val)
tab = pd.DataFrame({"threshold": thr, "precision": prec[:-1], "recall": rec[:-1]})
tab["flagged_share"] = [(p_val >= t).mean() for t in thr]
# cost-based: value = TP*benefit - FP*cost
benefit, cost = 50, 5
tab["value"] = [((p_val >= t) & (y_val == 1)).sum() * benefit - ((p_val >= t) & (y_val == 0)).sum() * cost
                for t in thr]
best = tab.loc[tab["value"].idxmax()]
```
Pick on validation data; report the result on test.

## Lift / gains table (stakeholder friendly)

```python
d = pd.DataFrame({"y": y_test, "p": p_test})
d["decile"] = pd.qcut(d["p"].rank(method="first", ascending=False), 10, labels=range(1, 11))
gains = d.groupby("decile", observed=True).agg(n=("y", "size"), positives=("y", "sum"), rate=("y", "mean"))
gains["lift"] = gains["rate"] / d["y"].mean()
gains["cum_capture"] = gains["positives"].cumsum() / d["y"].sum()
```
"The top 10% of scores contain 38% of churners (3.8× lift)."

## Calibration

```python
from sklearn.calibration import calibration_curve, CalibratedClassifierCV
frac_pos, mean_pred = calibration_curve(y_val, p_val, n_bins=10, strategy="quantile")
cal = CalibratedClassifierCV(model, method="isotonic", cv=5).fit(X_train, y_train)  # sigmoid if n small
```

## Uncertainty of a metric (bootstrap)

```python
from sklearn.metrics import roc_auc_score
rng = np.random.default_rng(0)
idx = np.arange(len(y_test))
aucs = []
for _ in range(1000):
    b = rng.choice(idx, len(idx))
    if len(np.unique(y_test[b])) == 2:
        aucs.append(roc_auc_score(y_test[b], p_test[b]))
print(np.percentile(aucs, [2.5, 97.5]))
```
Comparing two models: bootstrap the *difference* on the same resamples.

## Segment / slice analysis

```python
from sklearn.metrics import average_precision_score
seg = pd.DataFrame({"y": y_test, "p": p_test, "region": X_test["region"].values})
seg.groupby("region").apply(lambda g: pd.Series({
    "n": len(g), "prevalence": g.y.mean(),
    "pr_auc": average_precision_score(g.y, g.p) if g.y.nunique() == 2 else np.nan}))
```
Also slice by time (month) to detect drift and by data-quality segments.

## Interpretability

```python
from sklearn.inspection import permutation_importance, PartialDependenceDisplay
r = permutation_importance(model, X_val, y_val, scoring="average_precision", n_repeats=10, random_state=0)
imp = pd.Series(r.importances_mean, index=X_val.columns).sort_values(ascending=False)
PartialDependenceDisplay.from_estimator(model, X_val, features=imp.index[:3].tolist())

import shap                                        # tree models: fast TreeExplainer
explainer = shap.TreeExplainer(gbm_model)
sv = explainer(X_val_transformed)
shap.plots.beeswarm(sv)                            # global
shap.plots.waterfall(sv[0])                        # one prediction
```
Correlated features share/split importance — group them before interpreting.
Importance ≠ causal effect; never say "reducing X will reduce churn" from SHAP alone.

## Fairness checks (audit)

For each sensitive group g: selection rate P(ŷ=1|g), TPR, FPR, precision, calibration.
* Demographic parity ratio = min/max selection rate (the "80% rule" flags < 0.8).
* Equal opportunity = TPR gap; equalized odds = TPR and FPR gaps.
Library: `fairlearn.metrics.MetricFrame`. Fairness criteria conflict — document
which one matters for the use case, and involve legal/compliance where regulated
(credit, hiring, insurance, healthcare).

## Regression diagnostics

* Residuals vs. predicted (heteroscedasticity, bias at extremes).
* Error by segment and by actual-value bucket (models shrink toward the mean).
* Prediction intervals: quantile regression (`HistGradientBoostingRegressor(loss="quantile")`)
  or conformal prediction (`mapie`).

## Experiment tracking (MLflow)

```python
import mlflow
mlflow.set_experiment("churn-30d")
with mlflow.start_run(run_name="hgb-v3"):
    mlflow.log_params(params)
    mlflow.log_metrics({"pr_auc_val": pr_auc, "roc_auc_val": auc})
    mlflow.log_param("train_window", "2023-01-01..2024-06-30")
    mlflow.sklearn.log_model(pipe, name="model", input_example=X_val.head(5))   # MLflow 3; 2.x: artifact_path="model"
```

## Monitoring after deployment

| What | How | Alert when |
|------|-----|-----------|
| Input drift | PSI per feature vs. training | PSI > 0.25 |
| Score drift | distribution of scores, share above threshold | shift beyond expected band |
| Data quality | nulls/ranges on features | any required feature null-rate spike |
| Realised performance | metric once labels arrive (lagged) | below agreed floor |
| Business KPI | outcome of acted-on population vs. holdout | uplift disappears |

Keep a random holdout (not scored/actioned) to measure the model's business impact.
