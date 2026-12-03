---
name: analysis-reporting
description: >-
  Turn analysis into decisions: answer-first writing (pyramid principle, SCQA),
  executive summaries, quantified impact, honest uncertainty and caveat language,
  recommendations with owners, reproducibility appendices, choosing the format
  (slide, doc, notebook, dashboard, email/Slack update), and a review checklist
  for analyses before they ship. Use when the user asks to write up, summarize,
  present or communicate findings, draft an exec summary, stakeholder update,
  insight memo, readout, deck outline or "so what", review someone's analysis, or
  make results understandable for non-technical audiences.
---

# Analysis reporting

The deliverable is a decision, not a chart collection. Lead with the answer,
support it with the minimum evidence, be explicit about confidence.

## Project context first

Read `DATA_CONTEXT.md` for metric definitions (quote them exactly), industry
vocabulary, the audience/output location (`Where outputs go`), fiscal calendar,
and `Sensitive data` rules (no row-level PII in reports; aggregate small groups,
e.g. suppress cells with n < 10). If missing, suggest `/da-setup`.

## Workflow

1. **Frame**: who reads it, what decision they face, by when, and what they
   already believe. Write the question in one sentence.
2. **Draft the answer first** (one sentence, with a number and a direction):
   "Checkout redesign lifted conversion by 0.6 pp (95% CI 0.2–1.0), worth
   ≈ $1.4M/yr; recommend full rollout."
3. **Build the pyramid**: answer → 2–4 supporting findings (each with its key
   number and one chart/table) → evidence/methods in the appendix.
4. **Quantify impact** in the audience's units (money, customers, hours, risk),
   show the calculation and assumptions; give a range, not false precision.
5. **State confidence and caveats** with the language guide below.
6. **Recommend**: specific actions, owner, timing, expected effect, how success
   will be measured; include "what would change our mind".
7. **Pick the format** (table below) and fill the template:
   [assets/exec-summary.template.md](assets/exec-summary.template.md) for a 1-pager,
   [assets/analysis-report.template.md](assets/analysis-report.template.md) for the full write-up.
8. **Review** with the checklist before sending; ideally a second analyst (or the
   `analysis-reviewer` agent) checks numbers against the source.

## Structures

* **Pyramid principle (answer-first)**: governing thought → grouped, MECE
  supporting points → data. Readers can stop at any level and still get the point.
* **SCQA** for the opening paragraph: *Situation* (shared context) →
  *Complication* (what changed / the problem) → *Question* (what we need to decide)
  → *Answer* (our recommendation).
* **What / So what / Now what** for recurring updates and Slack/email posts.
* **Headline-driven slides**: each slide title is a full-sentence takeaway; the
  titles read in sequence tell the whole story.

## Quantifying impact

* Translate effects: Δ rate × volume × value per unit × time horizon.
  `0.6 pp × 2.1M checkouts/yr × $110 AOV = $1.39M/yr` — show it.
* Report absolute *and* relative changes ("+0.6 pp, +4.8% relative").
* Give ranges from confidence intervals or scenarios (low / base / high).
* Separate measured effects from extrapolations; flag assumptions (seasonality,
  novelty effects, adoption rates).
* Compare against a baseline or counterfactual, never just "before vs after"
  without controls when other things changed.

## Uncertainty and caveats language

| Evidence | Phrase |
|----------|--------|
| Randomised experiment, adequate power, significant | "X **caused** a Y change (95% CI …)" |
| Experiment, not significant, adequately powered | "No detectable effect; the effect is likely smaller than ±Z" |
| Experiment, underpowered | "Inconclusive — the test could not detect effects smaller than Z" |
| Observational with controls / quasi-experiment | "X is **associated with** Y; after controlling for A and B the gap is …" |
| Descriptive trend only | "Y rose after X; we have not established that X caused it" |
| Small n / data issues | "Directional only — based on N=… / known gap in …" |

Rules: say what you checked, not just what you assume; put the caveat next to
the claim it qualifies; never bury a caveat that would change the decision;
avoid "significant" unless you mean statistically significant (then give the
effect size and interval, not only the p-value).

## Choosing the format

| Situation | Format |
|-----------|--------|
| Decision needed from leadership | 1-page exec summary (+ appendix) or 3–7 headline slides |
| Deep dive for peers / methods scrutiny | Written report or notebook rendered to HTML |
| Recurring monitoring | Dashboard (`bi-dashboards` / `powerbi`) + short weekly narrative |
| Quick answer to an ad-hoc question | Slack/email: answer, 1 number, 1 chart, caveat, link |
| Hand-off for reuse | Notebook/scripts + README + data lineage |

## Writing rules

* First sentence = the answer. No "In this analysis we…" preambles.
* Numbers: round to decision precision (3 significant figures max), consistent
  units, thousands separators, period and filter stated.
* One idea per paragraph / slide. Charts titled with the takeaway
  (`data-visualization` rules).
* Plain language: define jargon once; prefer "customers who left" to "churned
  cohort attrition".
* Active voice and named owners in recommendations.
* Make it reproducible: link the query/notebook, data snapshot date, code version.

## Review checklist (before sending)

- [ ] The question and decision are stated; the answer is in the first two lines.
- [ ] Every number traces to a query/notebook cell; totals reconcile to a known
      source (finance, dashboard) or the difference is explained.
- [ ] Metric definitions match DATA_CONTEXT / semantic layer; time zone and
      period boundaries correct; partial periods excluded or flagged.
- [ ] Denominators correct; no averages of ratios; no double counting from joins.
- [ ] Comparisons are fair (same period length, seasonality, mix) — check Simpson's paradox.
- [ ] Causal language matches the evidence level.
- [ ] Uncertainty shown (CI, ranges, sample sizes); outliers and exclusions disclosed.
- [ ] Charts follow the design rules; tables readable; no PII.
- [ ] Recommendations are specific, owned, measurable.
- [ ] Reproducibility appendix complete.

## References

* [assets/exec-summary.template.md](assets/exec-summary.template.md) — one-page
  executive summary.
* [assets/analysis-report.template.md](assets/analysis-report.template.md) — full
  analysis write-up with methods and reproducibility appendix.
* Related skills: `data-visualization` (charts), `statistical-analysis` /
  `ab-testing` (uncertainty), `metrics-and-kpis` (definitions).
