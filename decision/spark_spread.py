"""Spark spread: power price minus fuel cost of generating.

fuel_cost ($/MWh) = heat_rate (GJ/MWh) * gas_price ($/GJ) + variable O&M ($/MWh)
spark_spread ($/MWh) = pool_price - fuel_cost

Gas price is the monthly Alberta market price (NIT, from Government of Alberta open
data; `ingest/gas_reference.py`), one $/GJ value, or the user's own daily AECO prices
(no free daily AECO feed allows reuse; see docs/market_notes.md). A gas day runs
08:00 to 08:00 Alberta time, so hours before 08:00 use the previous day's price.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from features.calendar import TZ

GAS_DAY_START_HOUR = 8
REFERENCE_GAS_PATH = Path("data/gas_reference_monthly.csv")


def fuel_cost(heat_rate_gj_per_mwh, gas_price_per_gj, vom: float = 0.0):
    return heat_rate_gj_per_mwh * gas_price_per_gj + vom


def spark_spread(prices: pd.Series, heat_rate_gj_per_mwh: float, gas_price_per_gj,
                 vom: float = 0.0) -> pd.Series:
    return prices - fuel_cost(heat_rate_gj_per_mwh, gas_price_per_gj, vom)


def gas_by_hour(hours_utc: pd.DatetimeIndex, daily: pd.Series | None, default: float) -> pd.Series:
    """$/GJ for each hour: the daily price of its gas day, else `default`.

    `daily` is indexed by gas-day date (datetime.date).
    """
    if daily is None:
        return pd.Series(float(default), index=hours_utc)
    gas_day = (hours_utc.tz_convert(TZ) - pd.Timedelta(hours=GAS_DAY_START_HOUR)).date
    return pd.Series(gas_day, index=hours_utc).map(daily).astype(float).fillna(default)


def read_daily_gas(file) -> pd.Series:
    """Parse a CSV with columns `date` (gas day) and `price` ($/GJ)."""
    df = pd.read_csv(file)
    df.columns = df.columns.str.strip().str.lower()
    if not {"date", "price"} <= set(df.columns):
        raise ValueError("CSV needs columns 'date' and 'price' ($/GJ)")
    dates = pd.to_datetime(df["date"]).dt.date
    return pd.Series(pd.to_numeric(df["price"]).to_numpy(), index=dates).groupby(level=0).last()


def monthly_gas_daily(end, path=REFERENCE_GAS_PATH) -> pd.Series:
    """Daily $/GJ from the monthly market price, through `end` (a date).

    Each gas day gets its month's price; days after the last published month carry
    that month's price forward.
    """
    monthly = pd.read_csv(path, parse_dates=["month"]).set_index("month")["market_price"]
    days = pd.date_range(monthly.index.min(), pd.Timestamp(end), freq="D")
    return monthly.reindex(days, method="ffill").set_axis(days.date)
