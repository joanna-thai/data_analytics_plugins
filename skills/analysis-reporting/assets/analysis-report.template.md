# <Title stating the main finding>

| | |
|---|---|
| **Author** | <name> |
| **Reviewers** | <names> |
| **Date** | <YYYY-MM-DD> |
| **Status** | Draft / In review / Final |
| **Stakeholders** | <who asked, who decides> |

## 1. Summary (answer first)

<SCQA in one paragraph: Situation · Complication · Question · Answer. Include the
key number with its uncertainty and the recommendation.>

## 2. Question and decision

- **Business question:** <one sentence>
- **Decision it informs:** <what will be done differently depending on the answer>
- **Success / failure criteria agreed up front:** <e.g. ship if lift ≥ 0.3 pp>
- **Out of scope:** <what this analysis does not cover>

## 3. Key findings

### 3.1 <Finding as a full sentence>
<Evidence: number, comparison, chart (title = takeaway), short interpretation.>

### 3.2 <Finding>
<…>

### 3.3 <Finding>
<…>

## 4. Impact

<Calculation in the audience's units with assumptions and a low/base/high range.>

| Scenario | Assumptions | Impact |
|----------|-------------|--------|
| Low | <…> | <…> |
| Base | <…> | <…> |
| High | <…> | <…> |

## 5. Recommendations

| # | Action | Owner | Timing | Expected effect | Measurement |
|---|--------|-------|--------|-----------------|-------------|
| 1 | <…> | <…> | <…> | <…> | <…> |

## 6. Confidence, limitations and risks

- **Evidence type:** <experiment / quasi-experiment / observational / descriptive>
- **Limitations:** <data gaps, bias, short window, novelty effect, small n>
- **Alternative explanations considered:** <and why they were ruled in/out>
- **What would change our conclusion:** <…>

## 7. Methods

- **Data sources:** <tables/views with grain, e.g. `analytics.fct_orders` (1 row per order)>
- **Population & filters:** <who/what is included and excluded, and why>
- **Period & time zone:** <dates, UTC/local, partial periods handling>
- **Metric definitions:** <exact definitions or link to DATA_CONTEXT / semantic layer>
- **Approach:** <statistical method, model, tests, assumptions checked>
- **Validation:** <reconciliation to finance/dashboard; sanity checks performed>

## Appendix A — Reproducibility

- **Code:** <repo path / notebook link @ commit hash>
- **Queries:** <file paths>
- **Data snapshot:** <date/time pulled; table versions / time-travel timestamp>
- **Environment:** <Python/R versions, key packages, warehouse>
- **How to rerun:** `<command>`

## Appendix B — Supporting tables and charts

<Detailed breakdowns, robustness checks, segment results.>
