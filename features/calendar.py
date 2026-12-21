"""Calendar features for Alberta (America/Edmonton).

Handles the daylight-saving switch: the spring day has 23 hours and the fall day
has 25. All joins use UTC; local time is derived for features and display.
"""

from __future__ import annotations

import pandas as pd

TZ = "America/Edmonton"


def issue_time(hours_utc: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Forecast issue time for each target hour: local midnight starting its local day, in UTC."""
    return hours_utc.tz_convert(TZ).normalize().tz_convert("UTC")


def calendar_features(hours_utc: pd.DatetimeIndex) -> pd.DataFrame:
    """Local hour of day, day of week, month, weekend and DST flags."""
    local = hours_utc.tz_convert(TZ)
    return pd.DataFrame(
        {
            "hour_local": local.hour,
            "day_of_week": local.day_of_week,
            "month": local.month,
            "is_weekend": (local.day_of_week >= 5).astype(int),
            "is_dst": (local.map(lambda t: t.dst().total_seconds() > 0)).astype(int),
        },
        index=hours_utc,
    )
