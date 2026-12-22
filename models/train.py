"""Train the day-ahead price model with scikit-learn.

- P10, P50, P90: one HistGradientBoostingRegressor per quantile (loss="quantile").
- P(price > $200/MWh): HistGradientBoostingClassifier, isotonic-calibrated.

The last CALIBRATION_DAYS of the training data calibrate two things on a model
fit without them, before the final refit on all the data:
- conformal widening of the P10 to P90 band so it holds ~80% of prices;
- the P(spike) alert threshold that maximizes F1 for spikes.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import precision_recall_curve

from features.build import FEATURE_COLUMNS, build_features, load_market

QUANTILES = (0.1, 0.5, 0.9)
CALIBRATION_DAYS = 90
# Spike classifier recency: weight halves every 180 days (adopted). Options tested in
# models/experiment_spike_recency.py; see docs/experiments/spike_recency.md.
SPIKE_RECENCY: dict = {"half_life_days": 180}
# Band adjustment per local hour of day instead of one value: tested and rejected
# (models/experiment_band_by_hour.py; docs/experiments/band_by_hour.md).
BAND_BY_HOUR = False
MODEL_PATH = Path("artifacts/model.joblib")


def conformal_adjustment(y, p10, p90, coverage: float = 0.8) -> float:
    """Amount to widen (or, if negative, narrow) both band edges for the target coverage.

    Conformalized quantile regression score: max(p10 - y, y - p90).
    """
    scores = np.maximum(np.asarray(p10) - y, np.asarray(y) - p90)
    n = len(scores)
    level = min(1.0, np.ceil((n + 1) * coverage) / n)
    return float(np.quantile(scores, level, method="higher"))


def best_spike_threshold(is_spike, p_spike, default: float = 0.5) -> float:
    """P(spike) cutoff that maximizes F1; `default` when the window has no spikes."""
    is_spike = np.asarray(is_spike, dtype=int)
    if is_spike.sum() == 0:
        return default
    precision, recall, thresholds = precision_recall_curve(is_spike, p_spike)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[np.argmax(f1)])


def recency_subset(
    train: pd.DataFrame, window_days: int | None = None, half_life_days: float | None = None
) -> tuple[pd.DataFrame, np.ndarray | None]:
    """Optionally keep only the last `window_days` and/or weight rows by age (weight 0.5 at `half_life_days`)."""
    newest = train.index.max()
    if window_days is not None:
        train = train[train.index > newest - pd.Timedelta(days=window_days)]
    weights = None
    if half_life_days is not None:
        age_days = (newest - train.index) / pd.Timedelta(days=1)
        weights = 0.5 ** (np.asarray(age_days) / half_life_days)
    return train, weights


def _split_calibration(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cutoff = train.index.max() - pd.Timedelta(days=CALIBRATION_DAYS)
    return train[train.index <= cutoff], train[train.index > cutoff]


def _fit_quantiles(train: pd.DataFrame) -> dict:
    X, y = train[FEATURE_COLUMNS], train["pool_price"]
    return {
        q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300, random_state=0).fit(X, y)
        for q in QUANTILES
    }


def _fit_spike_classifier(train: pd.DataFrame, recency: dict):
    train, weights = recency_subset(train, **recency)
    return CalibratedClassifierCV(
        HistGradientBoostingClassifier(max_iter=300, random_state=0), method="isotonic", cv=3
    ).fit(train[FEATURE_COLUMNS], train["spike"], sample_weight=weights)


def fit_spike(train: pd.DataFrame, recency: dict | None = None):
    """Spike classifier fit on all of `train`, and its alert threshold set on the calibration window."""
    recency = SPIKE_RECENCY if recency is None else recency
    proper, calib = _split_calibration(train)
    p_calib = _fit_spike_classifier(proper, recency).predict_proba(calib[FEATURE_COLUMNS])[:, 1]
    return _fit_spike_classifier(train, recency), best_spike_threshold(calib["spike"], p_calib)


def band_adjustment(calib: pd.DataFrame, p10, p90, by_hour: bool | None = None):
    """Conformal band adjustment: one float, or an array of 24 indexed by local hour.

    Hours absent from the calibration window fall back to the global value.
    """
    by_hour = BAND_BY_HOUR if by_hour is None else by_hour
    p10, p90 = np.asarray(p10), np.asarray(p90)
    overall = conformal_adjustment(calib["pool_price"], p10, p90)
    if not by_hour:
        return overall
    hours = calib["hour_local"].to_numpy()
    y = calib["pool_price"].to_numpy()
    return np.array([
        conformal_adjustment(y[hours == h], p10[hours == h], p90[hours == h]) if (hours == h).any() else overall
        for h in range(24)
    ])


def apply_band_adjustment(p10, p90, hours, adjust) -> tuple[np.ndarray, np.ndarray]:
    """Widen (or narrow) both edges by `adjust`, a float or a per-local-hour array."""
    adj = adjust if np.isscalar(adjust) else np.asarray(adjust)[np.asarray(hours)]
    return np.asarray(p10) - adj, np.asarray(p90) + adj


def finalize_quantiles(q: np.ndarray, hours, adjust) -> np.ndarray:
    """Raw (P10, P50, P90) columns -> sorted, band-adjusted, clipped to market bounds."""
    q = np.sort(q, axis=1)
    q[:, 0], q[:, 2] = apply_band_adjustment(q[:, 0], q[:, 2], hours, adjust)
    return np.clip(np.sort(q, axis=1), 0, 999.99)  # no quantile crossing; market bounds


def fit_quantiles_calibrated(train: pd.DataFrame) -> tuple[dict, pd.DataFrame, np.ndarray]:
    """Quantile models fit on all of `train`, plus calibration-window rows and their
    sorted quantile predictions from models fit without that window."""
    proper, calib = _split_calibration(train)
    proper_models = _fit_quantiles(proper)
    q = np.sort(np.column_stack([proper_models[q].predict(calib[FEATURE_COLUMNS]) for q in QUANTILES]), axis=1)
    return _fit_quantiles(train), calib, q


def fit(train: pd.DataFrame) -> dict:
    models, calib, q = fit_quantiles_calibrated(train)
    models["interval_adjust"] = band_adjustment(calib, q[:, 0], q[:, 2])
    models["spike"], models["spike_threshold"] = fit_spike(train)
    return models


def _raw_predict(models: dict, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    q = np.column_stack([models[q].predict(X) for q in QUANTILES])
    return q, models["spike"].predict_proba(X)[:, 1]


def predict(models: dict, features: pd.DataFrame) -> pd.DataFrame:
    q, p_spike = _raw_predict(models, features[FEATURE_COLUMNS])
    hours = features["hour_local"].to_numpy()
    q = finalize_quantiles(q, hours, models["interval_adjust"])
    return pd.DataFrame(
        {
            "p10": q[:, 0],
            "p50": q[:, 1],
            "p90": q[:, 2],
            "p_spike": p_spike,
            "spike_alert": (p_spike >= models["spike_threshold"]).astype(int),
            "interval_adjust": apply_band_adjustment(0.0, 0.0, hours, models["interval_adjust"])[1],
            "spike_threshold": models["spike_threshold"],
        },
        index=features.index,
    )


def train() -> None:
    """Fit on all settled hours and save to artifacts/."""
    data = build_features(load_market()).dropna(subset=["pool_price"])
    models = fit(data)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(models, MODEL_PATH)
    print(
        f"trained on {len(data):,} hours, mean band adjust {np.mean(models['interval_adjust']):+.1f} $/MWh, "
        f"spike threshold {models['spike_threshold']:.3f}, saved {MODEL_PATH}"
    )


if __name__ == "__main__":
    train()
