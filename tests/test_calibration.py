"""Interval widening and spike alert threshold, both chosen on a calibration window."""

import numpy as np

from models import metrics
from models.train import best_spike_threshold, conformal_adjustment


def test_conformal_adjustment_reaches_target_coverage():
    rng = np.random.default_rng(0)
    y = rng.normal(50, 20, 2000)
    p10, p90 = np.full_like(y, 45.0), np.full_like(y, 55.0)  # far too narrow
    q = conformal_adjustment(y, p10, p90, coverage=0.8)
    assert q > 0
    assert metrics.interval_coverage(y, p10 - q, p90 + q) >= 0.8


def test_conformal_adjustment_shrinks_wide_intervals():
    y = np.linspace(0, 100, 500)
    assert conformal_adjustment(y, np.full_like(y, -500.0), np.full_like(y, 600.0)) < 0


def test_best_spike_threshold_separates_classes():
    is_spike = np.array([0, 0, 0, 0, 1, 1])
    p = np.array([0.01, 0.05, 0.1, 0.12, 0.2, 0.3])
    t = best_spike_threshold(is_spike, p)
    assert np.array_equal(p >= t, is_spike.astype(bool))


def test_best_spike_threshold_defaults_without_spikes():
    assert best_spike_threshold(np.zeros(10), np.linspace(0, 0.4, 10)) == 0.5
