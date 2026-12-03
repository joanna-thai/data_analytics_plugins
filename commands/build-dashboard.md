---
description: Plan and build a dashboard (KPIs, layout, measures, filters) in Power BI, Tableau, Looker, Streamlit or Excel
argument-hint: "<topic / audience> [--tool …]"
---

Dashboard request: $ARGUMENTS

Use the `bi-dashboards` skill (plus `powerbi` / `excel-reporting` when that's the tool)
and the `metrics-and-kpis` skill for definitions. Delegate building to the
`viz-designer` agent.
1. Define audience, decisions supported, and 3–7 KPIs with exact definitions.
2. Sketch the layout (KPI row → trends → breakdowns → detail) and filters/drill paths.
3. Build the data layer (aggregated model / measures) then the visuals.
4. Validate every KPI against an independent query; document refresh and owners.
Deliver: spec (markdown), the build artefacts, and a validation table.
