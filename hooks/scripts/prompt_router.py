#!/usr/bin/env python3
"""UserPromptSubmit hook: suggest the most relevant data skill(s)/agent for a prompt.

Adds a short routing hint only when a pattern matches clearly; silent otherwise.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import disabled, emit, read_event, run  # noqa: E402

ROUTES = [
    (r"\bwhy (did|has|is)\b.*\b(drop|dip|declin|fall|fell|spike|increas|jump|chang|down|up)\w*"
     r"|\broot[- ]cause\b|\banomal(y|ies)\b", "metric-investigation skill / metric-investigator agent"),
    (r"\ba/?b[- ]?test\b|\bexperiment\b|\bsample size\b|\bstatistical(ly)? significan|\bp[- ]?value\b|\bpower analysis\b",
     "ab-testing + statistical-analysis skills / statistician agent"),
    (r"\bforecast\w*\b|\bpredict\w* (next|future)\b|\bdemand plan", "time-series-forecasting skill"),
    (r"\b(churn|propensity|classif\w*|regression model|train (a )?model|feature importance|xgboost|scikit)\b",
     "ml-modeling skill / data-scientist agent"),
    (r"\bdax\b|\bpower ?bi\b|\bpbix\b|\bpbip\b|\btmdl\b|\bpower query\b", "powerbi skill"),
    (r"\bexcel\b|\bxlsx\b|\bspreadsheet\b|\bpivot ?table\b", "excel-reporting skill"),
    (r"\btableau\b|\blooker\b|\blookml\b|\bstreamlit\b|\bmetabase\b|\bsuperset\b|\bdashboard\b", "bi-dashboards skill"),
    (r"\b(chart|plot|graph|visuali[sz]\w*)\b", "data-visualization skill"),
    (r"\bdbt\b|\bsemantic layer\b|\bmetricflow\b", "dbt-analytics-engineering skill / analytics-engineer agent"),
    (r"\bslow (query|sql)\b|\boptimi[sz]e (the |this |my )?(query|sql)\b|\bexplain plan\b|\bbytes (scanned|billed)\b|\bcredits?\b",
     "sql-performance skill"),
    (r"\b(snowflake|databricks|bigquery|redshift|synapse|fabric|motherduck)\b.*\b(connect|auth|credential|login|mcp)\w*",
     "warehouse-connections skill (/connect-warehouse)"),
    (r"\b(data quality|validate|reconcil\w*|duplicates?|sanity check)\b", "data-quality skill / data-quality-auditor agent"),
    (r"\b(pii|gdpr|hipaa|ccpa|anonymi[sz]\w*|pseudonymi[sz]\w*|mask(ing)?)\b", "data-privacy-governance skill"),
    (r"\b(kpi|metric definition|define (the )?metric|north star)\b", "metrics-and-kpis skill"),
    (r"\b(eda|explore|profil\w*)\b.*\b(data|dataset|table|csv|parquet)\b", "exploratory-data-analysis skill / data-explorer agent"),
    (r"\b(exec(utive)? summary|write[- ]?up|stakeholder|report)\b", "analysis-reporting skill"),
]


def main() -> None:
    if disabled("prompt_router"):
        return
    event = read_event()
    prompt = (event.get("prompt") or "").lower()
    if not prompt or prompt.startswith("/") or len(prompt) > 4000:
        return
    hits = []
    for pattern, target in ROUTES:
        if re.search(pattern, prompt) and target not in hits:
            hits.append(target)
        if len(hits) == 2:
            break
    if hits:
        emit("UserPromptSubmit", additionalContext=(
            "data-analytics routing hint: consider the " + " and the ".join(hits)
            + ". Read DATA_CONTEXT.md first if present."))


if __name__ == "__main__":
    run(main)
