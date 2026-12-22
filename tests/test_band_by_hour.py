"""Band adjustment: one global value, or one per local hour of day."""

import numpy as np
import pandas as pd

from models import metrics
from models.train import apply_band_adjustment, band_adjustment


def _calib(seed=0):
    rng = np.random.default_rng(seed)
    hours = np.tile(np.arange(24), 200)
    noise_scale = np.where(hours == 19, 60.0, 5.0)  # one volatile hour
    y = rng.normal(0, 1, len(hours)) * noise_scale
    df = pd.DataFrame({"hour_local": hours, "pool_price": y})
    p10, p90 = np.full(len(y), -10.0), np.full(len(y), 10.0)
    return df, p10, p90


def test_global_adjustment_is_a_single_number():
    df, p10, p90 = _calib()
    assert isinstance(band_adjustment(df, p10, p90, by_hour=False), float)


def test_per_hour_adjustment_covers_each_hour():
    df, p10, p90 = _calib()
    adj = band_adjustment(df, p10, p90, by_hour=True)
    assert len(adj) == 24 and adj[19] > adj[3]
    test, t10, t90 = _calib(seed=1)
    lo, hi = apply_band_adjustment(t10, t90, test["hour_local"], adj)
    for h in (3, 19):
        m = test["hour_local"] == h
        assert metrics.interval_coverage(test.pool_price[m], lo[m], hi[m]) >= 0.75


def test_missing_hour_falls_back_to_global():
    df, p10, p90 = _calib()
    keep = df["hour_local"] != 5
    adj = band_adjustment(df[keep], p10[keep], p90[keep], by_hour=True)
    assert adj[5] == band_adjustment(df[keep], p10[keep], p90[keep], by_hour=False)


def test_apply_global_adjustment():
    lo, hi = apply_band_adjustment(np.array([0.0]), np.array([10.0]), pd.Series([7]), 2.5)
    assert lo[0] == -2.5 and hi[0] == 12.5
