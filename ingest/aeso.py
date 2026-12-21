"""AESO ingestion.

Sources
- Historical backfill: AESO hourly pool price file, 2001 to July 2025.
- Live: AESO API (free self-serve key in AESO_API_KEY) for pool price, supply and
  demand, outages, interties and merit order.
- Wind and solar forecast and actual data, posted by year.

Notes
- Store timestamps as both UTC and Alberta local hour-ending (HE01..HE24) so the
  daylight-saving switch never creates duplicate or missing hours.
- Merit order is published with a lag (~60 days). Ingest it for analysis, but it
  must never be a live model input.
"""

from __future__ import annotations

import argparse


def backfill_pool_price(path: str) -> None:
    """Load the 2001 to July 2025 hourly pool price file into data/raw."""
    raise NotImplementedError


def fetch_pool_price(start: str, end: str):
    """Pull pool price (and AESO's 2-hour-ahead forecast) from the API."""
    raise NotImplementedError


def fetch_wind_solar(year: int):
    """Pull wind and solar forecast and actual generation for a year."""
    raise NotImplementedError


def fetch_supply_demand(start: str, end: str):
    """Pull current supply and demand, including intertie flows and outages."""
    raise NotImplementedError


def fetch_merit_order(start: str, end: str):
    """Pull lagged merit order data (analysis only, never a forecast input)."""
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["backfill", "incremental"], default="incremental")
    parser.parse_args()
    raise NotImplementedError


if __name__ == "__main__":
    main()
