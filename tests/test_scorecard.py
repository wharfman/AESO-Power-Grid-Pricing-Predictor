"""Scorecard: pass/fail benchmarks computed from backtest predictions."""

import numpy as np
import pandas as pd
import pytest

from models.scorecard import scorecard


def _predictions(seed=0, good=True):
    idx = pd.date_range("2024-01-01", "2025-12-31 23:00", freq="h", tz="UTC")
    rng = np.random.default_rng(seed)
    n = len(idx)
    price = rng.gamma(2, 30, n)
    price[rng.random(n) < 0.05] = 500.0
    spike = (price > 200).astype(int)
    if good:
        # tight point forecast, band with ~10% outside each edge, informative spike probability
        p50 = price + rng.normal(0, 5, n)
        u = rng.random(n)  # 10% of hours below the band, 10% above, 80% inside
        p10 = np.where(u < 0.1, price + 1, price - 20)
        p90 = np.where(u > 0.9, price - 1, price + 20)
        p_spike = np.where(spike == 1, 0.6, 0.02)
    else:
        p50 = np.zeros(n)
        p10, p90 = p50 - 1, p50 + 1
        p_spike = np.full(n, 0.5)
    return pd.DataFrame(
        {
            "pool_price": price,
            "spike": spike,
            "p10": p10,
            "p50": p50,
            "p90": p90,
            "p_spike": p_spike,
            "spike_alert": (p_spike >= 0.5).astype(int),
            "same_hour_yesterday": np.roll(price, 24),
            "same_hour_last_week": np.roll(price, 168),
            "spike_rate_trailing_90d": 0.05,
        },
        index=idx,
    )


def test_scorecard_has_expected_checks_and_groups():
    card = scorecard(_predictions())
    assert set(card["result"]) <= {"PASS", "FAIL", "N/A"}
    assert {"year", "season", "hour"} <= set(card["by"])
    hour_checks = set(card.loc[card["by"] == "hour", "check"])
    assert hour_checks == {"P10-P90 coverage"}


def test_good_model_passes_core_checks():
    card = scorecard(_predictions(good=True))
    core = card[card["check"].isin(["P50 MAE skill vs best baseline", "Spike Brier skill vs trailing rate",
                                    "Spike average precision lift"])]
    assert (core["result"] == "PASS").all()


def test_bad_model_fails():
    card = scorecard(_predictions(good=False))
    for check in ["P50 MAE skill vs best baseline", "P10-P90 coverage", "Spike Brier skill vs trailing rate"]:
        assert (card.loc[card["check"] == check, "result"] == "FAIL").any(), check


def test_spike_checks_not_applicable_without_spikes():
    pred = _predictions()
    pred["pool_price"] = pred["pool_price"].clip(upper=150)
    pred["spike"] = 0
    card = scorecard(pred)
    spike_rows = card[card["check"].str.startswith("Spike")]
    assert (spike_rows["result"] == "N/A").all()


@pytest.mark.parametrize("value,expected", [(0.80, "PASS"), (0.76, "FAIL"), (0.84, "FAIL")])
def test_coverage_band(value, expected):
    from models.scorecard import CHECKS

    assert CHECKS["P10-P90 coverage"].judge(value) == expected
