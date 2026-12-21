"""AECO natural gas price ingestion.

Free daily AECO prices are hard to find. Confirm a source and its terms of use
before relying on it, and record the decision in docs/market_notes.md.
Prices are stored in CAD/GJ with the trade date and the gas day they apply to.
"""

from __future__ import annotations

import argparse


def fetch_aeco_daily(start: str, end: str):
    """Pull daily AECO prices (source TBD; see module docstring)."""
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["backfill", "incremental"], default="incremental")
    parser.parse_args()
    raise NotImplementedError


if __name__ == "__main__":
    main()
