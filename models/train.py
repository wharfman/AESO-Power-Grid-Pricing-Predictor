"""Train the 24-hour-ahead price model with scikit-learn.

Outputs
- P10, P50, P90: one HistGradientBoostingRegressor per quantile (loss="quantile").
- P(price > $200/MWh): HistGradientBoostingClassifier, probability calibrated.
"""

from __future__ import annotations

QUANTILES = (0.1, 0.5, 0.9)


def train(train_start: str, train_end: str):
    """Fit quantile regressors and the spike classifier; save to artifacts/."""
    raise NotImplementedError


if __name__ == "__main__":
    raise NotImplementedError
