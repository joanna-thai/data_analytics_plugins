---
description: Build and backtest a time-series forecast with baselines and prediction intervals
argument-hint: "<series / table> <horizon, e.g. 13 weeks> [grain]"
---

Forecast: $ARGUMENTS

Delegate to the `data-scientist` agent using the `time-series-forecasting` skill.
Check history length, gaps, seasonality and calendar effects; start with naive and
seasonal-naive baselines; compare candidate models with rolling-origin backtests
(MASE/WAPE); return the forecast with prediction intervals, a chart, the backtest
table and the assumptions (events, holidays, structural breaks).
