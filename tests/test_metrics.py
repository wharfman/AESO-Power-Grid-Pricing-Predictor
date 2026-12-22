"""Metric tests (MAE, pinball loss, spike precision and recall, coverage)."""

import math

import numpy as np

from models import metrics


def test_pinball_loss_median_equals_half_mae():
    y, p = np.array([0, 50, 300.0]), np.array([10, 40, 100.0])
    assert math.isclose(metrics.pinball_loss(y, p, 0.5), metrics.mae(y, p) / 2)


def test_metrics_handle_zero_prices():
    y = np.zeros(5)
    assert metrics.mae(y, np.ones(5)) == 1.0
    assert math.isfinite(metrics.pinball_loss(y, np.ones(5), 0.9))


def test_spike_precision_recall():
    p, r = metrics.spike_precision_recall([1, 1, 0, 0], [1, 0, 1, 0])
    assert (p, r) == (0.5, 0.5)
    assert math.isnan(metrics.spike_precision_recall([0, 0], [0, 0])[0])


def test_interval_coverage():
    assert metrics.interval_coverage([5, 15, 25], [0, 0, 0], [10, 20, 20]) == 2 / 3


def test_brier_score():
    assert metrics.brier_score([1, 0], [1.0, 0.0]) == 0.0
    assert metrics.brier_score([1, 0], [0.5, 0.5]) == 0.25


def test_calibration_error():
    assert metrics.calibration_error([0, 1, 0, 1], [0.0, 1.0, 0.0, 1.0]) == 0.0
    # every forecast 0.5, half of events happen: perfectly calibrated
    assert metrics.calibration_error([0, 1, 0, 1], [0.5] * 4) == 0.0
    # forecast 0.9, events never happen
    assert np.isclose(metrics.calibration_error([0, 0], [0.9, 0.9]), 0.9)
