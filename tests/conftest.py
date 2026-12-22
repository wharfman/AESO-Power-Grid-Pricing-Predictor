"""Shared pytest fixtures: a synthetic hourly market spanning both 2024 DST switches."""

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def market() -> pd.DataFrame:
    idx = pd.date_range("2024-02-20", "2024-11-20", freq="h", tz="UTC")
    rng = np.random.default_rng(0)
    n = len(idx)
    return pd.DataFrame(
        {
            "pool_price": rng.uniform(0, 400, n).round(2),
            "aeso_price_forecast": rng.uniform(0, 400, n),
            "load_actual": rng.uniform(9000, 12000, n),
            "load_forecast": rng.uniform(9000, 12000, n),
            "wind_forecast": rng.uniform(0, 4000, n),
            "wind_forecast_min": rng.uniform(0, 2000, n),
            "wind_forecast_max": rng.uniform(2000, 4000, n),
            "wind_capacity_mw": 4500.0,
            "wind_actual": rng.uniform(0, 4000, n),
            "solar_forecast": rng.uniform(0, 1500, n),
            "solar_capacity_mw": 1800.0,
            "solar_actual": rng.uniform(0, 1500, n),
            "outage_thermal_mw": rng.uniform(1000, 5000, n),
            "available_dispatchable_mw": rng.uniform(9000, 13000, n),
        },
        index=idx,
    )
