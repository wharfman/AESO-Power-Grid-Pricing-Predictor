"""Metric tests (MAE, pinball loss, spike precision and recall, coverage)."""

import pytest

pytestmark = pytest.mark.skip(reason="models/metrics.py not implemented")


def test_pinball_loss_median_equals_half_mae():
    ...


def test_metrics_handle_zero_prices():
    ...
