"""Evaluation metrics.

MAPE is deliberately absent: ~8% of 2025 hours settled at $0, which breaks
percentage errors.
"""

from __future__ import annotations

import numpy as np


def mae(y_true, y_pred) -> float:
    return float(np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred))))


def pinball_loss(y_true, y_pred, quantile: float) -> float:
    diff = np.asarray(y_true) - np.asarray(y_pred)
    return float(np.mean(np.maximum(quantile * diff, (quantile - 1) * diff)))


def spike_precision_recall(is_spike, predicted_spike) -> tuple[float, float]:
    """Precision and recall for spike hours. NaN when undefined (no predicted / no actual spikes)."""
    actual = np.asarray(is_spike, dtype=bool)
    pred = np.asarray(predicted_spike, dtype=bool)
    tp = np.sum(actual & pred)
    precision = tp / pred.sum() if pred.sum() else float("nan")
    recall = tp / actual.sum() if actual.sum() else float("nan")
    return float(precision), float(recall)


def brier_score(is_spike, p_spike) -> float:
    """Mean squared error of spike probabilities; no alert threshold needed."""
    return float(np.mean((np.asarray(p_spike) - np.asarray(is_spike, dtype=float)) ** 2))


def interval_coverage(y_true, p10, p90) -> float:
    """Share of hours inside the P10 to P90 band (target: 0.80)."""
    y = np.asarray(y_true)
    return float(np.mean((y >= np.asarray(p10)) & (y <= np.asarray(p90))))
