"""Weather ingestion from Open-Meteo.

Use archived *forecasts* (what was known at issue time), not observed weather,
for model features. Observed weather is kept only for diagnostics.
Key locations: Calgary, Edmonton, Fort McMurray, and the southern Alberta wind belt.
"""

from __future__ import annotations

import argparse


def fetch_historical_forecasts(start: str, end: str):
    """Pull archived forecasts (temperature, wind speed at hub height, cloud cover)."""
    raise NotImplementedError


def fetch_latest_forecast():
    """Pull the current forecast for the next 48 hours."""
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["backfill", "incremental"], default="incremental")
    parser.parse_args()
    raise NotImplementedError


if __name__ == "__main__":
    main()
