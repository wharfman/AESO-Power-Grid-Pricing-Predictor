"""Hourly decision: generate, buy, or shift load.

Rules, applied to whatever price signal a strategy supplies:
- Turbine: run at maximum when the expected spark spread is positive, else at its
  minimum (must-run for steam). Surplus over site load is exported to the pool;
  a shortfall is bought from it.
- Flexible load: each day, move `flexible_load_mw` out of the `shift_hours` hours
  ranked riskiest (`shift_rank`, default the price) into the `shift_hours` cheapest
  of the remaining hours. Daily energy is unchanged.
With actual prices, both rules give the lowest cost any plan of this form can reach,
so perfect foresight is the upper bound on savings.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from decision.spark_spread import fuel_cost


@dataclass(frozen=True)
class SiteConfig:
    site_load_mw: float
    turbine_min_mw: float
    turbine_max_mw: float
    heat_rate_gj_per_mwh: float
    vom_per_mwh: float = 0.0
    flexible_load_mw: float = 0.0
    shift_hours: int = 0

    def __post_init__(self):
        if not 0 <= self.turbine_min_mw <= self.turbine_max_mw:
            raise ValueError("need 0 <= turbine minimum <= turbine maximum")
        if not 0 <= self.flexible_load_mw <= self.site_load_mw:
            raise ValueError("flexible load must be between 0 and site load")
        if self.shift_hours < 0:
            raise ValueError("shift hours must be >= 0")


# Illustrative oil sands cogeneration site; the page starts from these values.
DEFAULT_SITE = SiteConfig(site_load_mw=100, turbine_min_mw=40, turbine_max_mw=130,
                          heat_rate_gj_per_mwh=9.5, vom_per_mwh=4.0, flexible_load_mw=10,
                          shift_hours=3)
DEFAULT_GAS = 2.0  # $/GJ


def plan_dispatch(site: SiteConfig, price: pd.Series, gas, day: pd.Series,
                  shift_rank: pd.Series | None = None) -> pd.DataFrame:
    """Hourly plan from a price signal: generation, load after shifting, pool import (+) / export (-).

    `gas` is $/GJ (scalar or Series on the same index); `day` labels the day each hour
    belongs to (shifting stays within a day).
    """
    run_max = price > fuel_cost(site.heat_rate_gj_per_mwh, gas, site.vom_per_mwh)
    generation = pd.Series(np.where(run_max, site.turbine_max_mw, site.turbine_min_mw),
                           index=price.index, dtype=float)

    shifted = pd.Series(0.0, index=price.index)
    if site.shift_hours and site.flexible_load_mw:
        rank = price if shift_rank is None else shift_rank
        k = np.minimum(site.shift_hours, day.groupby(day).transform("size") // 2)
        out = rank.groupby(day).rank(ascending=False, method="first") <= k
        into = price.where(~out, np.inf).groupby(day).rank(method="first") <= k
        shifted = shifted.mask(out, -site.flexible_load_mw).mask(into, site.flexible_load_mw)

    load = site.site_load_mw + shifted
    return pd.DataFrame({"generation_mw": generation, "load_mw": load, "shifted_mw": shifted,
                         "net_import_mw": load - generation})
