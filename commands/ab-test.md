---
description: Design (sample size, duration) or analyse (SRM, effect, CI, decision) an A/B test
argument-hint: "design | analyze  <details or data path>"
---

A/B test request: $ARGUMENTS

Delegate to the `statistician` agent using the `ab-testing` skill.
- **design**: hypothesis, primary + guardrail metrics, randomisation unit, MDE, power,
  sample size and duration (`scripts/ab_test.py sample-size`), risks (novelty, peeking).
- **analyze**: SRM check first, then effect + 95% CI per metric (`analyze-proportions` /
  `analyze-means`, or CUPED/delta-method when needed), guardrails, segment cuts labelled
  exploratory with multiple-comparison correction, and a ship / don't ship / extend
  recommendation with reasoning.
