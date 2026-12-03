# Backtesting & evaluation

## Rolling-origin (time-series cross-validation)

```
history ───────────────────────────────────────────────▶
window 1: [train .................][h]
window 2: [train ......................][h]
window 3: [train ...........................][h]
```
* `h` = production horizon; `step_size` = how often you re-forecast in production.
* Use ≥ 4–6 windows spanning at least one full seasonal cycle (peaks and troughs).
* Expanding window (default) or sliding window if old history is no longer representative.
* Refit (or at least re-forecast) at each origin exactly as production would.

Manual version (any model with fit/predict):

```python
import numpy as np, pandas as pd

def rolling_backtest(y: pd.Series, fit_predict, h: int, n_windows: int, step: int):
    """y: series with DatetimeIndex. fit_predict(train_series, h) -> np.array of length h."""
    rows = []
    for w in range(n_windows, 0, -1):
        cutoff = len(y) - w * step - (h - step)
        train, test = y.iloc[:cutoff], y.iloc[cutoff:cutoff + h]
        pred = fit_predict(train, len(test))
        rows.append(pd.DataFrame({"cutoff": y.index[cutoff - 1], "ds": test.index,
                                  "horizon": np.arange(1, len(test) + 1), "y": test.values, "yhat": pred}))
    return pd.concat(rows, ignore_index=True)

def seasonal_naive(train, h, m=7):
    last = train.iloc[-m:].values
    return np.resize(last, h)
```

## Metrics

```python
def mae(y, f):   return np.mean(np.abs(y - f))
def rmse(y, f):  return np.sqrt(np.mean((y - f) ** 2))
def wape(y, f):  return np.sum(np.abs(y - f)) / np.sum(np.abs(y))          # aka MAD/mean; robust, volume-weighted
def smape(y, f): return np.mean(2 * np.abs(y - f) / (np.abs(y) + np.abs(f)))  # bounded 0–2; still unstable near 0
def bias(y, f):  return np.sum(f - y) / np.sum(y)                           # + = over-forecast
def mase(y, f, y_train, m=1):
    scale = np.mean(np.abs(y_train[m:] - y_train[:-m]))                     # in-sample seasonal-naive MAE
    return mae(y, f) / scale                                                # < 1 beats seasonal naive (in-sample)
def coverage(y, lo, hi): return np.mean((y >= lo) & (y <= hi))
```

| Metric | Use | Avoid when |
|--------|-----|-----------|
| MAE | single series, same units | comparing series of different scale |
| RMSE | big misses are costly | outliers dominate |
| MAPE | stakeholders insist; all y ≫ 0 | zeros/small values; asymmetric |
| WAPE | business reporting across many items | — (default) |
| MASE | comparing across series; vs. naive | — (good default for model selection) |
| Bias | systematic over/under forecasting | — always report |
| Coverage / pinball loss | intervals / quantile forecasts | — |

Aggregate across windows and series; also report by horizon step (error grows with h)
and by segment (top sellers vs. long tail).

## Feature engineering for ML forecasters

* Lags ≥ horizon (for direct h-step forecasting) — `lag_7`, `lag_14`, `lag_28`, `lag_364`.
* Rolling stats on lagged values: `rolling_mean_7(lag_7)`, `rolling_std_28`.
* Calendar: day-of-week, week-of-year, month, day-of-month, is_month_end, fiscal period.
* Events: holidays (`holidays` package, country-specific), paydays, promotions,
  price changes, school breaks, outages (as known-in-advance or dummies).
* Static: item/store attributes; target encoding computed within training folds.
* Strategy: recursive (one model, feeds predictions back) vs. direct (one model
  per horizon) — direct avoids error accumulation for long h.

```python
from mlforecast import MLForecast
from mlforecast.lag_transforms import RollingMean
import lightgbm as lgb
mlf = MLForecast(models=[lgb.LGBMRegressor(n_estimators=500, learning_rate=0.05)],
                 freq="D", lags=[7, 14, 28],
                 lag_transforms={7: [RollingMean(window_size=7)], 28: [RollingMean(window_size=28)]},
                 date_features=["dayofweek", "month"])
cv = mlf.cross_validation(df, h=28, n_windows=6, step_size=28)
```

## Holidays & events

* Prophet: `Prophet(holidays=df_holidays)` with `lower_window`/`upper_window` for
  pre/post effects; `m.add_country_holidays("US")`.
* statsmodels `SARIMAX(exog=...)` with dummies; ETS has no exog → model residuals or use MSTL + regression.
* Moving holidays (Easter, Ramadan, Lunar New Year, Black Friday) break naive YoY comparisons — align by event.

## Prediction intervals

* Model-based (ETS/ARIMA) assume the model is right — often too narrow.
* Empirical: quantiles of backtest residuals by horizon → add to point forecast.
* Conformal prediction (`statsforecast` `ConformalIntervals`, `mapie`) — distribution-free, calibrated on backtests.
* Quantile regression for ML models (LightGBM `objective="quantile"`).
Check coverage in the backtest; widen if 80% intervals cover < 75%.

## Hierarchical reconciliation

```python
from hierarchicalforecast.core import HierarchicalReconciliation
from hierarchicalforecast.methods import BottomUp, MinTrace
hrec = HierarchicalReconciliation(reconcilers=[BottomUp(), MinTrace(method="mint_shrink")])
reconciled = hrec.reconcile(Y_hat_df=base_fc, Y_df=fitted_insample, S=S_df, tags=tags)
```
Bottom-up for stable granular series; MinT usually best overall.

## Communicating a forecast

```markdown
**Forecast: Q3 revenue $12.4M (80% interval $11.6M–$13.3M)**, +6% YoY.
- Method: AutoETS on weekly revenue (beat seasonal-naive by 18% WAPE over 8 backtests).
- Backtest accuracy at 13-week horizon: WAPE 5.9%, bias +1.2% (slight over-forecast).
- Assumes: no price change; July promo similar to last year.
- Risks: new competitor launch (not in history) could lower Aug–Sep.
- Tracking: forecast vs actual published weekly in <dashboard>.
```
