"""Issue and store the next 24-hour forecast (P10/P50/P90 and spike probability).

Forecasts are stored with their issue time so they can be scored later and never
overwritten.
"""

from __future__ import annotations


def predict(issue_time=None):
    raise NotImplementedError


def flag_anomalies(actuals, forecasts):
    """Flag hours outside the P10 to P90 band and list likely causes
    (low wind, generator outage, intertie limit)."""
    raise NotImplementedError


if __name__ == "__main__":
    predict()
