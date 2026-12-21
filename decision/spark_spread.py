"""Spark spread: power price minus fuel cost of generating.

fuel_cost ($/MWh) = heat_rate (GJ/MWh) * gas_price ($/GJ)  [+ optional variable O&M, carbon]
spark_spread ($/MWh) = pool_price - fuel_cost
"""

from __future__ import annotations

import pandas as pd


def fuel_cost(heat_rate_gj_per_mwh: float, gas_price_per_gj: float, vom: float = 0.0) -> float:
    raise NotImplementedError


def spark_spread(prices: pd.Series, heat_rate_gj_per_mwh: float, gas_price_per_gj: float) -> pd.Series:
    raise NotImplementedError
