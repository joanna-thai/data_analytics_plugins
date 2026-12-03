---
description: Write a rigorous metric definition (spec + SQL + semantic-layer snippet) so everyone computes it the same way
argument-hint: "<metric name> [context]"
---

Define metric: $ARGUMENTS

Use the `metrics-and-kpis` skill and its `metric-spec.template.yml`.
Pin definition, formula, grain, filters/exclusions, time zone, owner and source; place
the metric in a driver tree (inputs + guardrails); write reference SQL in the project
dialect and the semantic-layer version for the project's stack (dbt MetricFlow, LookML,
Power BI DAX measure, Cube). Flag differences from existing definitions in the repo.
