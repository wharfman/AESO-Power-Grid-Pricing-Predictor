"""Point-in-time feature builder.

Every feature for a target hour must have been known at the forecast issue time.
- Wind and solar: AESO forecasts as issued, never actuals.
- Weather: archived forecasts, never observations.
- Price lags: only hours settled before issue time (same hour yesterday, last week).
- Gas: the latest AECO price published before issue time.
- Merit order: excluded (published with ~60-day lag).
"""

from __future__ import annotations

import pandas as pd


def build_features(issue_time: pd.Timestamp, horizon_hours: int = 24) -> pd.DataFrame:
    """Return one row per target hour in (issue_time, issue_time + horizon]."""
    raise NotImplementedError


def build_training_set(start: str, end: str, horizon_hours: int = 24) -> pd.DataFrame:
    """Build features and targets for every issue time in a date range."""
    raise NotImplementedError
