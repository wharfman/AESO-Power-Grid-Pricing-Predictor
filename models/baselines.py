"""Simple baselines the model must beat, built from point-in-time features.

- same_hour_yesterday: price 24 hours earlier. On the 25-hour fall-back day the
  last target hour's lag falls after issue time, so it uses the last known price.
- same_hour_last_week: price 168 hours earlier.
AESO's own price forecast is short-horizon, so it is not a 24-hour baseline.
"""

from __future__ import annotations

import pandas as pd


def same_hour_yesterday(features: pd.DataFrame) -> pd.Series:
    return features["price_lag_24h"].fillna(features["price_last"])


def same_hour_last_week(features: pd.DataFrame) -> pd.Series:
    return features["price_lag_168h"]


def trailing_spike_rate(spike: pd.Series, issue_times: pd.Series) -> pd.Series:
    """Spike rate over the 90 days before each issue time (known at issue time).

    `spike` is an hourly 0/1 series of settled hours, indexed by UTC hour start.
    """
    trailing = spike.rolling(90 * 24, min_periods=30 * 24).mean()
    return pd.Series(trailing.reindex(issue_times - pd.Timedelta(hours=1)).to_numpy(), index=issue_times.index)
