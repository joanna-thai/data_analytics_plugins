---
description: Frame, build and evaluate a predictive model (classification/regression/segmentation) without leakage
argument-hint: "<target to predict> [data source]"
---

Modelling request: $ARGUMENTS

Delegate to the `data-scientist` agent using the `ml-modeling` skill: define target and
prediction time, build a leakage-safe dataset, baseline first, sklearn pipelines,
appropriate split (time/group), evaluation matched to the decision, explainability,
fairness check where people are affected, and a model card. Report against baseline.
