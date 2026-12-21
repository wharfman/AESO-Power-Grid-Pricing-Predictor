"""Train the day-ahead price model with scikit-learn.

- P10, P50, P90: one HistGradientBoostingRegressor per quantile (loss="quantile").
- P(price > $200/MWh): HistGradientBoostingClassifier, isotonic-calibrated.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from features.build import FEATURE_COLUMNS, build_features, load_market

QUANTILES = (0.1, 0.5, 0.9)
MODEL_PATH = Path("artifacts/model.joblib")


def fit(train: pd.DataFrame) -> dict:
    X, y = train[FEATURE_COLUMNS], train["pool_price"]
    models = {
        q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300, random_state=0).fit(X, y)
        for q in QUANTILES
    }
    models["spike"] = CalibratedClassifierCV(
        HistGradientBoostingClassifier(max_iter=300, random_state=0), method="isotonic", cv=3
    ).fit(X, train["spike"])
    return models


def predict(models: dict, features: pd.DataFrame) -> pd.DataFrame:
    X = features[FEATURE_COLUMNS]
    q = np.column_stack([models[q].predict(X) for q in QUANTILES])
    q = np.clip(np.sort(q, axis=1), 0, 999.99)  # no quantile crossing; market bounds
    return pd.DataFrame(
        {"p10": q[:, 0], "p50": q[:, 1], "p90": q[:, 2], "p_spike": models["spike"].predict_proba(X)[:, 1]},
        index=features.index,
    )


def train() -> None:
    """Fit on all settled hours and save to artifacts/."""
    data = build_features(load_market()).dropna(subset=["pool_price"])
    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump(fit(data), MODEL_PATH)
    print(f"trained on {len(data):,} hours, saved {MODEL_PATH}")


if __name__ == "__main__":
    train()
