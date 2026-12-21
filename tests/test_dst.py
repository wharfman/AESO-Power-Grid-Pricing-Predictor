"""Daylight-saving tests for America/Edmonton."""

import pytest

pytestmark = pytest.mark.skip(reason="features/calendar.py not implemented")


def test_spring_forward_day_has_23_hours():
    ...


def test_fall_back_day_has_25_hours_without_duplicates():
    ...


def test_lag_24h_uses_utc_not_local_clock():
    ...
