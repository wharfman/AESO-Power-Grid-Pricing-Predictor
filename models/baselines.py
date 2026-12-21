"""Simple baselines the model must beat.

- same_hour_yesterday: price 24 hours earlier
- same_hour_last_week: price 168 hours earlier
- aeso_forecast: AESO's own forecast, compared only at the 2-hour horizon
"""

from __future__ import annotations

import pandas as pd


def same_hour_yesterday(prices: pd.Series) -> pd.Series:
    raise NotImplementedError


def same_hour_last_week(prices: pd.Series) -> pd.Series:
    raise NotImplementedError
