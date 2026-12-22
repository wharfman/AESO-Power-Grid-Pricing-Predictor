"""Monthly Alberta gas prices from the Government of Alberta's open data.

Source: "Monthly reference price calculations [YEAR]" on open.alberta.ca, one PDF a
month, under the Open Government Licence - Alberta (https://open.alberta.ca/licence).
Each PDF gives:
- market_price: "Nova Inventory Transfer Purchase Price-Alberta Market Price from
  NGX" ($/GJ), the monthly NIT (AECO hub) price. Used as the site's gas price.
- reference_price: the Gas Reference Price ($/GJ), market price less intra-Alberta
  transport, used for royalties (field price, kept for reference).
PDFs appear about seven weeks after the month ends.

Writes data/gas_reference_monthly.csv (committed; small and openly licensed).
Run from the repo root: python -m ingest.gas_reference
"""

from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from pypdf import PdfReader

from decision.spark_spread import REFERENCE_GAS_PATH
from ingest.aeso import HEADERS, START_YEAR

API = "https://open.alberta.ca/api/3/action/package_show"
DATASET = "monthly-reference-price-calculations-{year}"
MARKET = re.compile(r"Alberta Market Price from NGX\s*\$\s*([\d.]+)")
REFERENCE = re.compile(r"Gas Reference Price\s*\$\s*([\d.]+)")


def parse_prices(text: str) -> tuple[float, float]:
    """(market_price, reference_price) in $/GJ from one PDF's text."""
    market, reference = MARKET.search(text), REFERENCE.search(text)
    if not (market and reference):
        raise ValueError("gas prices not found in PDF text")
    return float(market.group(1)), float(reference.group(1))


def fetch_year(year: int) -> list[dict]:
    resp = requests.get(API, params={"id": DATASET.format(year=year)}, headers=HEADERS, timeout=60)
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    rows = []
    for res in resp.json()["result"]["resources"]:
        if res.get("format", "").upper() != "PDF":
            continue
        month = pd.Timestamp(f"1 {res['name']}").date()  # resource names are like "December 2025"
        pdf = requests.get(res["url"], headers=HEADERS, timeout=120)
        pdf.raise_for_status()
        text = PdfReader(io.BytesIO(pdf.content)).pages[0].extract_text()
        if res["name"] not in " ".join(text.split()):
            raise ValueError(f"{res['url']} is not the {res['name']} issue")
        market, reference = parse_prices(text)
        rows.append({"month": month, "market_price": market, "reference_price": reference,
                     "source": res["url"]})
    return rows


def main(path: Path = REFERENCE_GAS_PATH) -> None:
    rows = [r for year in range(START_YEAR, date.today().year + 1) for r in fetch_year(year)]
    df = pd.DataFrame(rows).sort_values("month")
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"wrote {path}: {len(df)} months, {df.month.min()} to {df.month.max()}")


if __name__ == "__main__":
    main()
