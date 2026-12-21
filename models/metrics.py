"""Evaluation metrics.

MAPE is deliberately absent: ~8% of 2025 hours settled at $0, which breaks
percentage errors.
"""

from __future__ import annotations

import numpy as np

SPIKE_THRESHOLD = 200.0  # CAD/MWh


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    raise NotImplementedError


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, quantile: float) -> float:
    raise NotImplementedError


def spike_precision_recall(
    y_true: np.ndarray, p_spike: np.ndarray, threshold: float = 0.5
) -> tuple[float, float]:
    """Precision and recall for hours with price > SPIKE_THRESHOLD."""
    raise NotImplementedError


def interval_coverage(y_true: np.ndarray, p10: np.ndarray, p90: np.ndarray) -> float:
    """Share of hours inside the P10 to P90 band (target: 0.80)."""
    raise NotImplementedError
