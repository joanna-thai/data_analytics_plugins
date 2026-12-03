---
name: ml-modeling
description: >-
  Build, evaluate and hand off predictive machine-learning models for tabular
  business data (classification, regression, ranking, uplift-adjacent scoring):
  problem framing, baselines, train/validation/test and time-based splits,
  leakage prevention, scikit-learn Pipelines and ColumnTransformer, gradient
  boosting (XGBoost, LightGBM, CatBoost), hyperparameter tuning, metrics by
  problem type (ROC-AUC, PR-AUC for imbalance, calibration, RMSE/MAE),
  interpretability (permutation importance, SHAP), fairness checks, MLflow
  experiment tracking, deployment handoff and monitoring. Use when the user asks
  to "predict", "build a model", "churn model", "propensity", "lead scoring",
  "classification", "regression model", "feature engineering", "feature
  importance", "train", "tune", "overfitting", or "is this model good enough".
  For forecasting future values of a time series use time-series-forecasting.
---

# ML modelling

Deliver a model that beats a simple baseline on honest, leakage-free
validation, is explainable to stakeholders, and can be run again by someone else.

## Project context first

Read `DATA_CONTEXT.md` for the Python stack (pandas/polars/PySpark), compute
(local, Databricks, Snowflake ML/Snowpark, BigQuery ML, SageMaker, Vertex),
experiment tracking (MLflow?), sensitive attributes and the business metric
the model serves. If missing, infer from the repo and suggest `/da-setup`.

## Workflow

1. **Frame the decision.** Who acts on the prediction, when, and what does an
   error cost? Translate into: target definition, prediction time ("as of"
   date), horizon ("churn in next 30 days"), population, and the evaluation
   metric + threshold rule (e.g. "top 10% by score get an offer; maximise
   precision@10%"). Ask whether a rule or a simple model is enough.
2. **Build the dataset at the prediction point.** One row per entity per
   as-of date; features use only data available **before** the as-of date;
   label from the window after it. This is where most leakage happens — see
   the checklist below.
3. **Split honestly.** Time-ordered data → train on past, validate on later,
   test on latest (`TimeSeriesSplit` or explicit date cut-offs). Repeated
   entities → `GroupKFold` by entity. Otherwise stratified k-fold. Lock the
   test set away until the end.
4. **Baseline first.** Majority class / mean / last value / a single-feature
   rule / logistic regression. Every later model must beat it meaningfully.
5. **Pipeline everything** (`Pipeline` + `ColumnTransformer`) so preprocessing
   is fit on training folds only. Template below.
6. **Model & tune.** Gradient-boosted trees are the strong default for tabular
   data; regularized linear models when interpretability or small n matters.
   Tune with `RandomizedSearchCV`/Optuna on CV; early stopping for boosting.
7. **Evaluate** on the held-out test once: metric with CI (bootstrap), metric by
   segment, calibration, confusion matrix at the chosen threshold, business
   value (cost/benefit). See [references/model-evaluation.md](references/model-evaluation.md).
8. **Explain.** Permutation importance (on validation data), SHAP summary +
   a few individual explanations, partial dependence for top drivers. Sanity-check
   that top features make domain sense — surprises often mean leakage.
9. **Fairness & risk.** Compare error rates/selection rates across protected or
   sensitive groups (if lawful to use for auditing). Document limitations.
10. **Track & hand off.** Log params, metrics, data version and artifacts
    (MLflow). Model card: purpose, data window, metrics, limitations, owner,
    retraining cadence, monitoring (input drift, score drift, realised performance).

## Leakage checklist

- [ ] Every feature computable at prediction time (no `last_login` taken after the as-of date, no "days_to_churn").
- [ ] No target-derived features (aggregates that include the label period, target encoding fit on all data).
- [ ] Preprocessing (scaling, imputation, encoding, feature selection, SMOTE) fit inside CV folds only.
- [ ] Same entity not in both train and test (GroupKFold), unless predicting for known entities.
- [ ] Time split when the model will score the future.
- [ ] Duplicates removed before splitting.
- [ ] Suspiciously high scores (AUC > 0.95 on a hard business problem) investigated, not celebrated.

## Pipeline template

```python
import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import TimeSeriesSplit, cross_validate
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

num = ["tenure_days", "orders_90d", "spend_90d"]
cat = ["plan", "region", "channel"]
pre = ColumnTransformer([
    ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num),
    ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                      ("oh", OneHotEncoder(handle_unknown="ignore", min_frequency=20))]), cat),
])
baseline = Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=2000, class_weight="balanced"))])
gbm = HistGradientBoostingClassifier(learning_rate=0.05, max_iter=500, early_stopping=True,
                                     categorical_features="from_dtype", random_state=0)  # sklearn >= 1.4

df = df.sort_values("as_of_date")
X, y = df[num + cat], df["churned_30d"]
cv = TimeSeriesSplit(n_splits=5)
for name, model in {"logreg": baseline, "gbm": gbm}.items():
    Xm = X.astype({c: "category" for c in cat}) if name == "gbm" else X
    s = cross_validate(model, Xm, y, cv=cv, scoring=["roc_auc", "average_precision", "neg_brier_score"])
    print(name, {k: round(v.mean(), 4) for k, v in s.items() if k.startswith("test_")})
```

## Rules

* Report the metric that matches the decision (precision@k, recall at fixed
  precision, cost-weighted) — not accuracy on imbalanced data.
* Always report the baseline next to the model.
* Fix random seeds; record library versions and the data snapshot/query.
* Thresholds are business decisions: show the precision/recall/volume trade-off table.
* Never tune on the test set; if you looked at it, it is now a validation set.
* Prefer simpler models when the gain is within noise (CI overlap across folds).

## Pitfalls

* Class imbalance "fixed" with oversampling before the split (leakage) — use
  `class_weight`, threshold tuning, or resampling inside the pipeline (`imblearn.pipeline`).
* Using ROC-AUC alone for rare events (1%) — PR-AUC / precision@k are informative.
* Uncalibrated probabilities used as real probabilities (expected value calcs) —
  calibrate (`CalibratedClassifierCV`, isotonic for large n).
* Feature importance from impurity (biased to high-cardinality) — use permutation/SHAP.
* Training-serving skew: features computed differently in production SQL vs. notebook.
* Concept drift: performance from 2 years ago ≠ today; check by time slice.

## Techstack variants

| Stack | Notes |
|-------|-------|
| scikit-learn + LightGBM/XGBoost/CatBoost | default local stack; CatBoost handles categoricals natively |
| polars | build features in polars, `.to_pandas()` (or pass numpy) at the model boundary |
| Databricks | Spark for feature building, Feature Store/Unity Catalog feature tables, MLflow built in, `pandas_udf` for scoring at scale, AutoML for baselines |
| Snowflake | Snowpark ML (`snowflake.ml.modeling`) mirrors sklearn APIs in-warehouse; Model Registry for deployment |
| BigQuery | BigQuery ML: `CREATE MODEL ... OPTIONS(model_type='BOOSTED_TREE_CLASSIFIER')`, `ML.EVALUATE`, `ML.EXPLAIN_PREDICT` |
| Tracking | MLflow (`mlflow.autolog()`), Weights & Biases; model cards in repo |

## References

* [references/model-evaluation.md](references/model-evaluation.md) — metrics by
  problem type, threshold selection, calibration, bootstrap CIs, segment
  analysis, SHAP/permutation code, fairness metrics, monitoring and MLflow snippets.
