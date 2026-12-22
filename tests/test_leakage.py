"""Leakage tests: every feature must be known at forecast issue time."""

import numpy as np
import pandas as pd

from features.build import FEATURE_COLUMNS, OUTAGE_FEATURES, build_features

ISSUE = pd.Timestamp("2024-07-15 00:00", tz="America/Edmonton").tz_convert("UTC")


def test_features_unchanged_when_future_prices_change(market):
    before = build_features(market)
    changed = market.copy()
    changed.loc[changed.index >= ISSUE, "pool_price"] = 999.99
    after = build_features(changed)
    day = before["issue_time"] == ISSUE
    pd.testing.assert_frame_equal(before.loc[day, FEATURE_COLUMNS], after.loc[day, FEATURE_COLUMNS])


def test_no_actuals_or_lagged_data_in_features():
    banned = {"pool_price", "spike", "load_actual", "wind_actual", "solar_actual", "aeso_price_forecast"}
    assert banned.isdisjoint(FEATURE_COLUMNS)
    assert not any("merit" in c or "gas" in c for c in FEATURE_COLUMNS)


def test_uses_forecast_wind_not_actual(market):
    changed = market.copy()
    changed["wind_actual"] = 0.0
    pd.testing.assert_frame_equal(
        build_features(market)[FEATURE_COLUMNS], build_features(changed)[FEATURE_COLUMNS]
    )


def test_outage_features_use_only_the_hour_before_issue(market):
    # Recorded outages for target hours are final, not forecasts: changing them must not matter.
    before = build_features(market)
    changed = market.copy()
    changed.loc[changed.index >= ISSUE, ["outage_thermal_mw", "available_dispatchable_mw"]] = 0.0
    after = build_features(changed)
    day = before["issue_time"] == ISSUE
    pd.testing.assert_frame_equal(before.loc[day, OUTAGE_FEATURES], after.loc[day, OUTAGE_FEATURES])
    assert before.loc[day, "outage_thermal_mw"].nunique() == 1  # one midnight value for the whole day


def test_price_lags_are_before_issue_time(market):
    f = build_features(market)
    lag_source = f.index - pd.Timedelta(hours=24)
    assert np.all(f["price_lag_24h"].isna() | (lag_source < f["issue_time"]))
