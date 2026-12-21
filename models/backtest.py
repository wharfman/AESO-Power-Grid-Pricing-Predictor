"""Rolling-window backtest (never a random split).

Retrain on a rolling window, forecast the next period, step forward. Report
MAE, pinball loss, interval coverage and spike precision and recall by year,
since price levels shift a lot between years (2025 averaged ~30% below 2024).
Also scores stored live forecasts for the public accuracy tracker.
"""

from __future__ import annotations

import argparse


def rolling_backtest(start: str, end: str, train_window_days: int = 365, step_days: int = 7):
    raise NotImplementedError


def score_live_forecasts():
    """Compare stored forecasts with settled prices and append to the tracker."""
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-live", action="store_true")
    parser.parse_args()
    raise NotImplementedError


if __name__ == "__main__":
    main()
