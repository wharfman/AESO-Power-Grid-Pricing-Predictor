"""Point-in-time feature builder.

A forecast is issued at local midnight for every hour of that local day
(23, 24 or 25 target hours). Every feature for a target hour must have been
known at the issue time:
- Price: only hours that started before the issue time (settled by then).
- Load, wind, solar: AESO *forecasts*, never actuals. The wind/solar files carry
  no issue time, so their real horizon is unknown (see docs/model_card.md).
- Generator outages: AESO's record has no issue time, so only the hour before the
  issue time is used (the outage state at midnight), carried to every target hour.
- Merit order and AECO gas: not used.
"""

from __future__ import annotations

import pandas as pd

from features.calendar import calendar_features, issue_time

SPIKE_THRESHOLD = 200.0  # CAD/MWh

FEATURE_COLUMNS = [
    "horizon_h",
    "hour_local",
    "day_of_week",
    "month",
    "is_weekend",
    "is_dst",
    "load_forecast",
    "wind_forecast",
    "wind_forecast_spread",
    "wind_capacity_mw",
    "solar_forecast",
    "net_load_forecast",
    "price_lag_24h",
    "price_lag_168h",
    "price_last",
    "price_mean_24h",
    "price_max_24h",
    "price_mean_168h",
    "price_zero_share_168h",
]

# Candidate features, not model inputs: tested and rejected (docs/experiments/outages.md).
OUTAGE_FEATURES = [
    "outage_thermal_mw",
    "available_dispatchable_mw",
    "supply_cushion_mw",
]


def load_market() -> pd.DataFrame:
    """fct_hourly_market from the warehouse, indexed by tz-aware UTC hour start."""
    from ingest.warehouse import connect

    with connect(read_only=True) as con:
        df = con.sql("select * from fct_hourly_market order by hour_start_utc").df()
    df.index = pd.DatetimeIndex(df.pop("hour_start_utc")).tz_localize("UTC")
    return df


def build_features(market: pd.DataFrame) -> pd.DataFrame:
    """One row per target hour: issue_time, FEATURE_COLUMNS, and targets (pool_price, spike)."""
    t = market.index
    issue = issue_time(t)
    price = market["pool_price"]

    # Stats over the window ending at the last hour that started before issue time.
    asof = issue - pd.Timedelta(hours=1)

    def at_issue(series: pd.Series) -> pd.Series:
        return series.reindex(asof).to_numpy()

    def lag(hours: int) -> pd.Series:
        src = t - pd.Timedelta(hours=hours)
        values = price.reindex(src).to_numpy()
        return pd.Series(values, index=t).where(src < issue)

    out = calendar_features(t)
    out["issue_time"] = issue
    out["horizon_h"] = ((t - issue) / pd.Timedelta(hours=1)).astype(int) + 1
    out["load_forecast"] = market["load_forecast"]
    out["wind_forecast"] = market["wind_forecast"]
    out["wind_forecast_spread"] = market["wind_forecast_max"] - market["wind_forecast_min"]
    out["wind_capacity_mw"] = market["wind_capacity_mw"]
    out["solar_forecast"] = market["solar_forecast"]
    out["net_load_forecast"] = (
        market["load_forecast"] - market["wind_forecast"] - market["solar_forecast"]
    )
    out["price_lag_24h"] = lag(24)
    out["price_lag_168h"] = lag(168)
    out["price_last"] = at_issue(price)
    out["price_mean_24h"] = at_issue(price.rolling(24).mean())
    out["price_max_24h"] = at_issue(price.rolling(24).max())
    out["price_mean_168h"] = at_issue(price.rolling(168).mean())
    out["price_zero_share_168h"] = at_issue((price == 0).astype(float).rolling(168).mean())
    out["outage_thermal_mw"] = at_issue(market["outage_thermal_mw"])
    out["available_dispatchable_mw"] = at_issue(market["available_dispatchable_mw"])
    out["supply_cushion_mw"] = (
        out["available_dispatchable_mw"] + market["wind_forecast"] + market["solar_forecast"]
        - market["load_forecast"]
    )

    out["pool_price"] = price
    out["spike"] = (price > SPIKE_THRESHOLD).astype(int)
    out.index.name = "hour_start_utc"
    return out
