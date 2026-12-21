"""Daylight-saving tests for America/Edmonton (2024: Mar 10 spring, Nov 3 fall)."""

import pandas as pd

from features.build import build_features
from features.calendar import TZ


def _day(features, local_date):
    issue = pd.Timestamp(local_date, tz=TZ).tz_convert("UTC")
    return features[features["issue_time"] == issue]


def test_spring_forward_day_has_23_hours(market):
    day = _day(build_features(market), "2024-03-10")
    assert len(day) == 23
    assert list(day["horizon_h"]) == list(range(1, 24))


def test_fall_back_day_has_25_hours_without_duplicates(market):
    f = build_features(market)
    day = _day(f, "2024-11-03")
    assert len(day) == 25
    assert f.index.is_unique


def test_lag_24h_uses_utc_not_local_clock(market):
    f = build_features(market)
    day = _day(f, "2024-11-03")
    # 25th hour: 24 UTC hours earlier is after issue time, so the lag must be missing.
    assert pd.isna(day["price_lag_24h"].iloc[-1])
    first = day.index[0]
    assert day["price_lag_24h"].iloc[0] == market.loc[first - pd.Timedelta(hours=24), "pool_price"]
