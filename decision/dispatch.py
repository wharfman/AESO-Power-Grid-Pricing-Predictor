"""Hourly decision: generate, buy, or shift load.

Inputs: site load (MW), turbine capacity (MW), heat rate, gas price, and a price
forecast (P10/P50/P90). Generate when the expected spark spread is positive,
export surplus when generation exceeds site load, buy from the pool otherwise,
and shift flexible load away from high-spike-probability hours.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SiteConfig:
    site_load_mw: float
    turbine_capacity_mw: float
    heat_rate_gj_per_mwh: float
    gas_price_per_gj: float
    flexible_load_mw: float = 0.0


def plan_dispatch(site: SiteConfig, forecast):
    """Return an hourly plan: generation MW, pool import/export MW, load shifted."""
    raise NotImplementedError
