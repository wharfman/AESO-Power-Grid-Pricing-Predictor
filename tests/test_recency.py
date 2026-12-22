"""Recency options for the spike classifier: training window and half-life weights."""

import numpy as np
import pandas as pd

from models.train import recency_subset


def _frame(days):
    idx = pd.date_range("2024-01-01", periods=days * 24, freq="h", tz="UTC")
    return pd.DataFrame({"x": np.arange(len(idx))}, index=idx)


def test_no_recency_keeps_everything_unweighted():
    df = _frame(400)
    sub, w = recency_subset(df)
    assert len(sub) == len(df) and w is None


def test_window_keeps_only_recent_days():
    df = _frame(400)
    sub, _ = recency_subset(df, window_days=365)
    assert sub.index.min() > df.index.max() - pd.Timedelta(days=365)
    assert sub.index.max() == df.index.max()


def test_half_life_weights_halve():
    df = _frame(400)
    _, w = recency_subset(df, half_life_days=180)
    newest = df.index.max()
    at_half_life = df.index.get_loc(newest - pd.Timedelta(days=180))
    assert w[-1] == 1.0
    assert np.isclose(w[at_half_life], 0.5)
