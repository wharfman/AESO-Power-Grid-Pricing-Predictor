"""Leakage tests: every feature must be known at forecast issue time."""

import pytest

pytestmark = pytest.mark.skip(reason="features/build.py not implemented")


def test_price_lags_settled_before_issue_time():
    ...


def test_uses_forecast_wind_not_actual():
    ...


def test_merit_order_not_a_feature():
    ...


def test_gas_price_published_before_issue_time():
    ...
