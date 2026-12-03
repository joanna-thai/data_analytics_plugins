---
description: Create the right chart for a question in the project's tool (Python, Power BI, Excel, Tableau, Streamlit…)
argument-hint: "<data source> <question the chart should answer> [--tool powerbi|excel|python|tableau|streamlit]"
---

Visualize: $ARGUMENTS

Use the `data-visualization` skill. Tool = `--tool` if given, else `bi_tool` from
DATA_CONTEXT.md, else Python. Route to `powerbi`, `excel-reporting` or `bi-dashboards`
as the skill's router says.
1. State the single question and the audience; pick the chart from the decision table.
2. Prepare aggregated data (never chart unvalidated numbers).
3. Build with the house style (insight title, sorted, labelled, accessible colours).
4. Render and inspect the output; fix clutter/overlaps. Return file paths + code.
