"""Spark spread, dispatch and savings tests."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from decision.dispatch import SiteConfig, plan_dispatch
from decision.savings import compare_strategies, settle_plan
from decision.spark_spread import fuel_cost, gas_by_hour, monthly_gas_daily, spark_spread
from ingest.gas_reference import parse_prices

SITE = SiteConfig(site_load_mw=100, turbine_min_mw=30, turbine_max_mw=120,
                  heat_rate_gj_per_mwh=10, vom_per_mwh=5, flexible_load_mw=20, shift_hours=2)


def _hours(n=48):
    return pd.date_range("2024-06-01 06:00", periods=n, freq="h", tz="UTC", name="hour_start_utc")


def test_fuel_cost_and_spark_spread_sign():
    assert fuel_cost(10, 2.0, vom=5) == 25
    prices = pd.Series([10.0, 25.0, 100.0])
    assert list(np.sign(spark_spread(prices, 10, 2.0, vom=5))) == [-1, 0, 1]


def test_gas_by_hour_uses_gas_day_and_default():
    hours = pd.DatetimeIndex(["2024-06-01 13:00", "2024-06-01 15:00"], tz="UTC")  # 07:00, 09:00 MDT
    daily = pd.Series({pd.Timestamp("2024-06-01").date(): 3.0})
    # 07:00 local still belongs to the May 31 gas day (not in the file) -> default
    assert list(gas_by_hour(hours, daily, default=2.0)) == [2.0, 3.0]


def test_monthly_gas_fills_each_month_and_carries_last_forward(tmp_path):
    csv = tmp_path / "gas.csv"
    csv.write_text("month,market_price,reference_price\n2024-01-01,2.5,2.2\n2024-02-01,1.5,1.2\n")
    daily = monthly_gas_daily("2024-03-02", csv)
    d = pd.Timestamp
    assert daily[d("2024-01-31").date()] == 2.5
    assert daily[d("2024-02-01").date()] == 1.5
    assert daily[d("2024-03-02").date()] == 1.5  # not yet published: last month carried forward


def test_parse_prices_reads_market_and_reference_price():
    text = ("Gas Reference Price $2.71 /GJ\nBreakdown:\nNova Inventory Transfer Purchase "
            "Price-Alberta Market Price from NGX $3.053 /GJ\n")
    assert parse_prices(text) == (3.053, 2.71)
    with pytest.raises(ValueError):
        parse_prices("no prices here")


def test_site_config_rejects_bad_inputs():
    with pytest.raises(ValueError):
        SiteConfig(site_load_mw=100, turbine_min_mw=50, turbine_max_mw=40, heat_rate_gj_per_mwh=10)
    with pytest.raises(ValueError):
        SiteConfig(site_load_mw=10, turbine_min_mw=0, turbine_max_mw=40, heat_rate_gj_per_mwh=10,
                   flexible_load_mw=20)


def test_generates_at_max_only_when_spread_positive():
    idx = _hours(4)
    price = pd.Series([10.0, 30.0, 300.0, 24.0], index=idx)  # fuel cost 25
    plan = plan_dispatch(replace(SITE, shift_hours=0), price, gas=2.0, day=pd.Series(0, index=idx))
    assert list(plan["generation_mw"]) == [30, 120, 120, 30]
    assert list(plan["net_import_mw"]) == [70, -20, -20, 70]


def test_shift_moves_flexible_load_within_day_and_keeps_energy():
    idx = _hours(48)
    rng = np.random.default_rng(0)
    price = pd.Series(rng.uniform(0, 300, 48), index=idx)
    day = pd.Series(np.repeat([0, 1], 24), index=idx)
    plan = plan_dispatch(SITE, price, gas=2.0, day=day)
    for _, g in plan.groupby(day):
        assert g["load_mw"].sum() == pytest.approx(24 * SITE.site_load_mw)
        assert (g["shifted_mw"] < 0).sum() == SITE.shift_hours
        assert (g["shifted_mw"] > 0).sum() == SITE.shift_hours
        out = price[g.index][g["shifted_mw"] < 0]
        into = price[g.index][g["shifted_mw"] > 0]
        assert out.min() > into.max()


def test_settle_plan_charges_fuel_and_pool():
    idx = _hours(2)
    plan = pd.DataFrame({"generation_mw": [120.0, 30.0], "net_import_mw": [-20.0, 70.0]}, index=idx)
    cost = settle_plan(plan, pd.Series([100.0, 50.0], index=idx), gas=2.0, site=SITE)
    assert list(cost) == [120 * 25 - 20 * 100, 30 * 25 + 70 * 50]


def test_perfect_foresight_is_upper_bound_on_savings():
    idx = _hours(24 * 30)
    rng = np.random.default_rng(1)
    actual = pd.Series(rng.gamma(1.5, 40, len(idx)), index=idx)
    pred = pd.DataFrame({
        "pool_price": actual,
        "p50": actual * rng.uniform(0.5, 1.5, len(idx)),
        "p_spike": rng.uniform(0, 1, len(idx)),
        "same_hour_yesterday": actual.shift(24).fillna(actual.mean()),
    }, index=idx)
    costs = compare_strategies(SITE, pred, gas=2.0)
    total = costs.sum()
    assert total["perfect"] <= total["forecast"]
    assert total["perfect"] <= total["baseline"]
