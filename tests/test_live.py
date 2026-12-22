"""Live pipeline: report parsing, issue scheduling, never-overwrite storage, tracking."""

import numpy as np
import pandas as pd
import pytest

from ingest.live import parse_wind_solar_report
from models.predict import build_live_market, due_issue_time, store_forecast
from models.track import join_actuals

TZ = "America/Edmonton"


def _utc(local: str) -> pd.Timestamp:
    return pd.Timestamp(local, tz=TZ).tz_convert("UTC")


def test_alberta_time_rule_is_current():
    """Alberta moved to permanent UTC-6 on 2026-11-01. A stale tz database would shift live hours."""
    assert pd.Timestamp("2025-12-15 12:00", tz=TZ).utcoffset() == pd.Timedelta(hours=-7)
    assert pd.Timestamp("2026-12-15 12:00", tz=TZ).utcoffset() == pd.Timedelta(hours=-6)


def test_parse_report_handles_fall_back_duplicate_hour():
    text = "Forecast Transaction Date,Min,Most Likely,Max,Actual,MCR\n" + "\n".join(
        f"{t},1,2,3,,5000" for t in
        ["2025-11-02 00:00", "2025-11-02 01:00", "2025-11-02 01:00", "2025-11-02 02:00"]
    )
    df = parse_wind_solar_report(text)
    assert df["hour_start_utc"].is_unique
    assert list(df["hour_start_utc"].diff().dropna()) == [pd.Timedelta(hours=1)] * 3
    assert df.loc[0, "forecast_opt"] == 2 and df.loc[0, "capacity_mw"] == 5000


def test_parse_report_spring_forward_has_no_missing_utc_hour():
    text = "Forecast Transaction Date,Min,Most Likely,Max,Actual,MCR\n" + "\n".join(
        f"{t},1,2,3,,5000" for t in ["2026-03-08 01:00", "2026-03-08 03:00", "2026-03-08 04:00"]
    )
    df = parse_wind_solar_report(text)
    assert list(df["hour_start_utc"].diff().dropna()) == [pd.Timedelta(hours=1)] * 2


def test_due_issue_time_after_local_midnight():
    now = _utc("2026-12-22 00:20")
    assert due_issue_time(now, issued=set()) == _utc("2026-12-22 00:00")


def test_due_issue_time_none_if_already_issued_or_too_early():
    assert due_issue_time(_utc("2026-12-22 00:20"), issued={_utc("2026-12-22 00:00")}) is None
    assert due_issue_time(_utc("2026-12-22 00:05"), issued=set()) is None  # before the settle margin


def test_due_issue_time_dst_day_uses_local_midnight():
    # 2025-11-02 was a fall-back day (25 hours); local midnight was still 06:00 UTC.
    assert due_issue_time(_utc("2025-11-02 00:30"), issued=set()) == pd.Timestamp("2025-11-02 06:00", tz="UTC")
    # Since permanent UTC-6, local midnight is 06:00 UTC in winter too.
    assert due_issue_time(_utc("2026-12-22 00:30"), issued=set()) == pd.Timestamp("2026-12-22 06:00", tz="UTC")


def test_store_forecast_never_overwrites(tmp_path):
    fc = pd.DataFrame({"p50": [1.0]}, index=pd.DatetimeIndex([_utc("2026-12-22 00:00")], name="hour_start_utc"))
    path = store_forecast(fc, _utc("2026-12-22 00:00"), tmp_path)
    assert path.exists()
    with pytest.raises(FileExistsError):
        store_forecast(fc, _utc("2026-12-22 00:00"), tmp_path)


def test_live_market_uses_live_inputs_only_for_target_day():
    hist_idx = pd.date_range(_utc("2026-12-20 00:00"), _utc("2026-12-21 23:00"), freq="h")
    hist = pd.DataFrame({"pool_price": 50.0, "load_forecast": 10000.0, "wind_forecast": 1.0,
                         "wind_forecast_min": 0.0, "wind_forecast_max": 2.0, "wind_capacity_mw": 5000.0,
                         "solar_forecast": 0.0}, index=hist_idx)
    issue = _utc("2026-12-22 00:00")
    target = pd.date_range(issue, _utc("2026-12-22 23:00"), freq="h")
    load = pd.DataFrame({"hour_start_utc": target, "load_forecast": 11000.0})
    wind = pd.DataFrame({"hour_start_utc": target, "forecast_opt": 3000.0, "forecast_min": 2000.0,
                         "forecast_max": 4000.0, "capacity_mw": 5600.0})
    solar = pd.DataFrame({"hour_start_utc": target, "forecast_opt": 100.0})
    market = build_live_market(hist, load, wind, solar, issue)
    assert market.loc[hist_idx, "wind_forecast"].eq(1.0).all()  # history untouched
    assert market.loc[target, "wind_forecast"].eq(3000.0).all()
    assert market.loc[target, "load_forecast"].eq(11000.0).all()
    assert market.loc[target, "pool_price"].isna().all()
    assert market.index.is_unique and (market.index.to_series().diff().dropna() == pd.Timedelta(hours=1)).all()


def test_join_actuals_adds_price_and_spike():
    idx = pd.DatetimeIndex([_utc("2026-12-21 00:00"), _utc("2026-12-21 01:00"), _utc("2026-12-21 02:00")])
    forecasts = pd.DataFrame({"p50": [10.0, 20.0, 30.0]}, index=idx)
    prices = pd.Series([12.0, 250.0], index=idx[:2])
    joined = join_actuals(forecasts, prices)
    assert len(joined) == 3  # unsettled hour kept so today's forecast can be shown
    assert list(joined["spike"].iloc[:2]) == [0, 1] and pd.isna(joined["spike"].iloc[2])
    assert np.isclose(joined["pool_price"].iloc[1], 250.0) and pd.isna(joined["pool_price"].iloc[2])


def test_scorable_excludes_late_incomplete_and_unsettled():
    from models.track import scorable

    idx = pd.date_range(_utc("2026-12-21 00:00"), periods=4, freq="h")
    t = pd.DataFrame({
        "pool_price": [10.0, 10.0, 10.0, float("nan")],
        "inputs_complete": [True, False, True, True],
        "minutes_after_issue": [30, 30, 600, 30],
    }, index=idx)
    assert list(scorable(t).index) == [idx[0]]
