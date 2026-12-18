"""Weekly demand forecasting with leakage-free model selection.

Split: [ train | validation | test ]. The model is chosen on validation only,
then refitted on train+validation and scored once on the untouched test weeks.
"""
import logging
import warnings
from functools import lru_cache

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .config import HOLDOUT_FRACTION
from .data import load_data

try:
    from prophet import Prophet
    logging.getLogger("prophet").setLevel(logging.WARNING)
    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
except ImportError:  # the app still works without Prophet
    Prophet = None


def auto_detect_cutoff(counts, window=4, drop_ratio=0.35, check_last_n=4) -> int:
    """Trims the incomplete tail of the series (sudden collapse in the final weeks)."""
    s = np.asarray(counts, dtype=float)
    rolling = pd.Series(s).rolling(window, min_periods=1).mean().values
    cutoff = len(s)
    for i in range(len(s) - 1, max(len(s) - check_last_n - 1, 0), -1):
        if s[i] < drop_ratio * rolling[i - 1]:
            cutoff = i
        else:
            break
    return cutoff


def weekly_series(district_df: pd.DataFrame) -> pd.Series:
    """Order lines per week. Weeks with no orders are kept as zero."""
    s = district_df.set_index("timestamp").resample("W-MON", closed="left", label="left").size()
    return s.iloc[:auto_detect_cutoff(s.values)]


def _naive(y, h):
    return np.repeat(y.iloc[-1], h)


def _moving_average(y, h):
    return np.repeat(y.iloc[-4:].mean(), h)


def _sarima(y, h):
    best = None
    for order in [(0, 1, 1), (1, 1, 1), (2, 1, 1), (1, 0, 0), (2, 1, 2)]:
        for seasonal in [(0, 0, 0, 0), (1, 0, 0, 4)]:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = SARIMAX(y.values.astype(float), order=order, seasonal_order=seasonal).fit(disp=False)
            if best is None or fit.aic < best.aic:
                best = fit
    return np.asarray(best.forecast(h))


def _prophet(y, h):
    model = Prophet(weekly_seasonality=False, daily_seasonality=False,
                    yearly_seasonality=len(y) >= 104, changepoint_prior_scale=0.1)
    model.fit(pd.DataFrame({"ds": y.index, "y": y.values}))
    future = model.make_future_dataframe(periods=h, freq="W-MON", include_history=False)
    return model.predict(future)["yhat"].values


def _logged(fn):
    return lambda y, h: np.expm1(fn(np.log1p(y), h))


def candidates():
    models = {"Naive": _naive, "Moving average": _moving_average,
              "SARIMA": _sarima, "SARIMA (log)": _logged(_sarima)}
    if Prophet is not None:
        models.update({"Prophet": _prophet, "Prophet (log)": _logged(_prophet)})
    return models


def metrics(actual, predicted) -> dict:
    a, p = np.asarray(actual, float), np.asarray(predicted, float)
    ss_tot = ((a - a.mean()) ** 2).sum()
    return {
        "mae": float(np.abs(a - p).mean()),
        "rmse": float(np.sqrt(((a - p) ** 2).mean())),
        "mape": float(np.mean(np.abs(a - p) / np.where(a == 0, 1, a)) * 100),
        "r2": float(1 - ((a - p) ** 2).sum() / ss_tot) if ss_tot else 0.0,
    }


@lru_cache(maxsize=32)
def forecast_district(district: str) -> dict:
    df, source = load_data()
    y = weekly_series(df[df.state == district])
    if len(y) < 30:
        raise ValueError(f"{district}: at least 30 weeks of history are needed, found {len(y)}.")

    h = int(np.clip(round(len(y) * HOLDOUT_FRACTION), 6, 12))
    fit_part, val, test = y.iloc[:-2 * h], y.iloc[-2 * h:-h], y.iloc[-h:]
    train = y.iloc[:-h]

    rows, test_preds = [], {}
    for name, fn in candidates().items():
        try:
            val_mae = metrics(val, np.clip(fn(fit_part, h), 0, None))["mae"]
            pred = np.clip(fn(train, h), 0, None)
        except Exception as exc:
            logging.warning("Model %s failed for %s: %s", name, district, exc)
            continue
        test_preds[name] = pred
        rows.append({"model": name, "validation_mae": val_mae, **metrics(test, pred)})

    best = min(rows, key=lambda r: r["validation_mae"])["model"]
    naive_mae = next(r["mae"] for r in rows if r["model"] == "Naive")
    best_mae = next(r["mae"] for r in rows if r["model"] == best)
    return {
        "district": district, "source": source, "selected_model": best,
        "beats_naive": bool(best_mae < naive_mae), "holdout_weeks": h, "models": rows,
        "history": {"week": [str(d.date()) for d in y.index], "orders": [int(v) for v in y.values]},
        "forecast": {"week": [str(d.date()) for d in test.index],
                     "predicted": [float(v) for v in test_preds[best]],
                     "actual": [int(v) for v in test.values]},
    }
