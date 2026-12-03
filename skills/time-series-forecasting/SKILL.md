---
name: time-series-forecasting
description: >-
  Forecast business time series (sales, demand, revenue, traffic, call volume,
  inventory, cash) with honest backtesting: decomposition, seasonality and
  stationarity checks, baselines (naive, seasonal naive, moving average), ETS,
  ARIMA/SARIMA, Prophet, statsforecast/mlforecast, gradient boosting with lag
  and calendar features, hierarchical reconciliation, holiday and promotion
  effects, prediction intervals, and accuracy metrics (MAE, RMSE, MAPE pitfalls,
  sMAPE, WAPE, MASE). Use when the user asks to "forecast", "predict next
  month/quarter", "project", "budget/plan numbers", "demand planning",
  "seasonality", "trend", "time series", "ARIMA", "Prophet", or "how accurate is
  our forecast".
---

# Time-series forecasting

Produce forecasts that beat seasonal-naive in a rolling backtest, come with
prediction intervals, and are explained in terms the planner can challenge.

## Project context first

Read `DATA_CONTEXT.md` for the fiscal calendar, time zone, key metrics and
their definitions, known events (promotions, outages, pricing changes) and the
Python stack. If missing, infer from the repo and suggest `/da-setup`. Ask how
the forecast is used (granularity, horizon, which decision, acceptable error).

## Workflow

1. **Define**: target, aggregation level (SKU × store × day? total × month?),
   horizon (h), frequency, forecast origin cadence, and the decision it feeds.
   Forecast at the level decisions are made; reconcile if several levels are needed.
2. **Prepare the series**: regular time index with explicit zeros vs. missing,
   complete last period only, consistent time zone, outliers/structural breaks
   (COVID, outages, stock-outs → demand censored) flagged, units consistent.
3. **Explore**: plot the series; STL decomposition (trend/seasonality/remainder);
   seasonal periods (7 for daily-weekly, 12 monthly-yearly, 52 weekly-yearly,
   multiple for hourly); ACF/PACF; growth multiplicative or additive?
   Intermittency (many zeros) → Croston/TSB/ADIDA family.
4. **Baselines**: naive (last value), seasonal naive (same period last cycle),
   moving average, drift. These set the bar.
5. **Candidate models** (choose by data, not fashion):
   - Few series, clear seasonality → ETS (`AutoETS`), (S)ARIMA (`AutoARIMA`), Theta.
   - Strong holidays / multiple seasonality / changepoints → Prophet, MSTL, TBATS.
   - Many related series with covariates (price, promo, weather) → global
     gradient-boosting model with lag/rolling/calendar features (mlforecast, LightGBM).
   - Hierarchies (product → category → total) → reconcile (MinT, bottom-up).
6. **Backtest** with rolling origin over several cut-offs covering the full
   seasonal cycle — never a single split. See [references/backtesting.md](references/backtesting.md).
7. **Evaluate**: MASE or WAPE vs. baselines, bias (mean error), interval
   coverage (does the 80% interval contain ~80% of actuals?), errors by segment/horizon.
8. **Forecast & communicate**: point + intervals, chart with history, key
   assumptions (growth, events), what would change the forecast, and how
   accuracy will be tracked (forecast vs. actual table).

## Quick start (statsforecast)

```python
import pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import AutoETS, AutoARIMA, SeasonalNaive, Naive
# long format: unique_id, ds (datetime), y
sf = StatsForecast(models=[Naive(), SeasonalNaive(season_length=7),
                           AutoETS(season_length=7), AutoARIMA(season_length=7)],
                   freq="D", n_jobs=-1)
cv = sf.cross_validation(df=df, h=28, step_size=28, n_windows=6)    # rolling-origin backtest
fc = sf.forecast(df=df, h=28, level=[80, 95])                         # point + intervals
```

## Rules

* Always compare against seasonal naive; if a model can't beat it, ship the baseline.
* Backtest windows must mimic production: same horizon, same data availability
  (features known at forecast time only — future prices/promos only if planned in advance).
* Report intervals, not just points; check their empirical coverage.
* Forecast the driver, not the ratio, when possible (orders and AOV separately can beat revenue directly — test it).
* Log-transform multiplicative/positive series (back-transform with bias
  adjustment); forecast counts with non-negative models.
* Keep a forecast archive (origin date, horizon, forecast, actual) to measure real accuracy.

## Pitfalls

* MAPE: undefined at zero, explodes for small actuals, penalises over-forecasts
  more than under — use WAPE (Σ|e| / Σ|y|) or MASE for business reporting.
* Random train/test splits or k-fold on time series (leaks the future).
* Using features unavailable at forecast time (actual weather, actual promo uplift).
* Forecasting through structural breaks without intervention variables or trimming history.
* Partial last period (current month to date) treated as a full period.
* Aggregating forecasts from a model at one level and assuming they add up — reconcile.
* Over-fitted Prophet changepoints; default Prophet is often beaten by ETS — backtest.

## Techstack variants

| Stack | Tools |
|-------|-------|
| Python (classical) | `statsforecast` (fast AutoETS/AutoARIMA/MSTL/Croston), `statsmodels` (`ExponentialSmoothing`, `SARIMAX` with exog, `STL`) |
| Python (ML / global) | `mlforecast` + LightGBM (lags, rolling stats, date features), `skforecast`, `darts` (wide model zoo incl. N-BEATS/TFT) |
| Python (Prophet) | `prophet` with holidays, regressors, changepoint tuning |
| Hierarchical | `hierarchicalforecast` (MinT, BottomUp, TopDown) |
| SQL warehouses | BigQuery ML `ARIMA_PLUS` / `ARIMA_PLUS_XREG` (`ML.FORECAST`); Snowflake ML `SNOWFLAKE.ML.FORECAST`; Databricks AI/BI forecasting `ai_forecast()` |
| Excel / Power BI | Excel `FORECAST.ETS` (+ `FORECAST.ETS.CONFINT`), Forecast Sheet; Power BI line-chart forecast (ETS) for quick visuals — not for planning numbers without a backtest |

## References

* [references/backtesting.md](references/backtesting.md) — rolling-origin
  design, metric formulas and code (MAE, RMSE, WAPE, sMAPE, MASE, bias,
  coverage), feature engineering for ML forecasters, holidays/events,
  intervals, hierarchical reconciliation, communication template.
