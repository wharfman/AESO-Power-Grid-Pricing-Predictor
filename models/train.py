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


def _fit_models(train: pd.DataFrame) -> dict:
    X, y = train[FEATURE_COLUMNS], train["pool_price"]
    models = {
        q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300, random_state=0).fit(X, y)
        for q in QUANTILES
    }
    models["spike"] = CalibratedClassifierCV(
        HistGradientBoostingClassifier(max_iter=300, random_state=0), method="isotonic", cv=3
    ).fit(X, train["spike"])
    return models


def _raw_predict(models: dict, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    q = np.column_stack([models[q].predict(X) for q in QUANTILES])
    return q, models["spike"].predict_proba(X)[:, 1]


def fit(train: pd.DataFrame) -> dict:
    cutoff = train.index.max() - pd.Timedelta(days=CALIBRATION_DAYS)
    proper, calib = train[train.index <= cutoff], train[train.index > cutoff]
    q, p_spike = _raw_predict(_fit_models(proper), calib[FEATURE_COLUMNS])
    q = np.sort(q, axis=1)
    models = _fit_models(train)
    models["interval_adjust"] = conformal_adjustment(calib["pool_price"], q[:, 0], q[:, 2])
    models["spike_threshold"] = best_spike_threshold(calib["spike"], p_spike)
    return models


def predict(models: dict, features: pd.DataFrame) -> pd.DataFrame:
    q, p_spike = _raw_predict(models, features[FEATURE_COLUMNS])
    q = np.sort(q, axis=1)
    q[:, 0] -= models["interval_adjust"]
    q[:, 2] += models["interval_adjust"]
    q = np.clip(np.sort(q, axis=1), 0, 999.99)  # no quantile crossing; market bounds
    return pd.DataFrame(
        {
            "p10": q[:, 0],
            "p50": q[:, 1],
            "p90": q[:, 2],
            "p_spike": p_spike,
            "spike_alert": (p_spike >= models["spike_threshold"]).astype(int),
            "interval_adjust": models["interval_adjust"],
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
        f"trained on {len(data):,} hours, band adjust {models['interval_adjust']:+.1f} $/MWh, "
        f"spike threshold {models['spike_threshold']:.3f}, saved {MODEL_PATH}"
    )


if __name__ == "__main__":
    train()
