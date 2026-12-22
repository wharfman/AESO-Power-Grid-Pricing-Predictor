"""Value of the forecast in dollars.

Compare the cost of following the plan built from:
- our forecast (P50 decides the turbine; spike probability picks hours to shift out of)
- a baseline forecast (same hour yesterday, for both)
- perfect foresight (actual prices; the upper bound)
All plans are settled at actual pool prices with the same gas price.
"""

from __future__ import annotations

import pandas as pd

from decision.dispatch import SiteConfig, plan_dispatch
from decision.spark_spread import fuel_cost
from features.calendar import TZ

STRATEGIES = {
    # name: (price column that decides the turbine, column ranking hours to shift out of)
    "forecast": ("p50", "p_spike"),
    "baseline": ("same_hour_yesterday", "same_hour_yesterday"),
    "perfect": ("pool_price", "pool_price"),
}


def settle_plan(plan: pd.DataFrame, actual_prices: pd.Series, gas, site: SiteConfig) -> pd.Series:
    """Hourly cost ($): fuel burned plus pool purchases, minus export revenue."""
    fuel = plan["generation_mw"] * fuel_cost(site.heat_rate_gj_per_mwh, gas, site.vom_per_mwh)
    return fuel + plan["net_import_mw"] * actual_prices


def local_day(index: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(index.tz_convert(TZ).date, index=index)


def plans(site: SiteConfig, pred: pd.DataFrame, gas) -> dict[str, pd.DataFrame]:
    day = local_day(pred.index)
    return {name: plan_dispatch(site, pred[price], gas, day, shift_rank=pred[rank])
            for name, (price, rank) in STRATEGIES.items()}


def compare_strategies(site: SiteConfig, pred: pd.DataFrame, gas) -> pd.DataFrame:
    """Hourly cost of each strategy on settled hours (columns: forecast, baseline, perfect).

    Plans cover whole days (as made at issue time); only settled hours are costed.
    """
    settled = pred["pool_price"].notna()
    if not isinstance(gas, (int, float)):
        gas = gas.reindex(pred.index)
    gas_settled = gas if isinstance(gas, (int, float)) else gas[settled]
    return pd.DataFrame({name: settle_plan(plan[settled], pred.loc[settled, "pool_price"],
                                           gas_settled, site)
                         for name, plan in plans(site, pred, gas).items()})


def summarize(costs: pd.DataFrame) -> pd.Series:
    """Totals, savings vs baseline, and share of the perfect-foresight savings captured."""
    total = costs.sum()
    possible = total["baseline"] - total["perfect"]
    saved = total["baseline"] - total["forecast"]
    return pd.Series({**total.to_dict(), "saved_vs_baseline": saved,
                      "share_of_perfect": saved / possible if possible > 0 else float("nan")})
