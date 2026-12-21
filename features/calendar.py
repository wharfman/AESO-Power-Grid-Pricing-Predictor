"""Calendar features for Alberta (America/Edmonton).

Handles the daylight-saving switch: the spring day has 23 hours and the fall day
has 25. All joins use UTC; local hour-ending is derived for display and features.
"""

from __future__ import annotations

import pandas as pd

TZ = "America/Edmonton"


def calendar_features(hours_utc: pd.DatetimeIndex) -> pd.DataFrame:
    """Hour of day, day of week, month, Alberta holidays, DST flag."""
    raise NotImplementedError
