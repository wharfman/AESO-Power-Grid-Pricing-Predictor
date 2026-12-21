"""Value of the forecast in dollars.

Compare the cost of following the plan built from:
- our forecast
- a baseline forecast (same hour yesterday)
- perfect foresight (actual prices; the upper bound)
All plans are settled at actual pool prices.
"""

from __future__ import annotations


def settle_plan(plan, actual_prices, site) -> float:
    raise NotImplementedError


def compare_strategies(site, forecast, baseline, actual_prices):
    raise NotImplementedError
