"""AESO ingestion into DuckDB raw tables.

Sources
- AESO API gateway (key in AESO_API_KEY, sent as the `API-KEY` header): pool price
  with AESO's own short-horizon price forecast, and Alberta internal load with
  AESO's load forecast. History goes back to 2001.
- Wind and solar forecast vs actual: yearly CSVs on aeso.ca (2022 onward). The
  files hold one forecast per hour with no issue time, so the forecast horizon is
  unknown (documented limitation, see docs/model_card.md).
- Generator outages and available capability by fuel (AIES Gen Capacity API, at
  most 31 days per request). Past hours hold AESO's final record, with no issue
  time, so features may only use the hour before the issue time.

All timestamps are stored as naive UTC hour-beginning (`hour_start_utc`).
Merit order is published with a ~60-day lag and must never be a model input.
"""

from __future__ import annotations

import argparse
import io
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

from ingest.warehouse import connect

load_dotenv()

API_BASE = "https://apimgw.aeso.ca/public"
WIND_SOLAR_PAGE = "https://aeso.ca/grid/grid-planning/forecasting/wind-and-solar-power-forecasting/"
START_YEAR = 2022  # first year of AESO wind/solar forecast files
OUTAGE_MAX_DAYS = 30  # API allows 31 days, counted in hours (a 25-hour fall-back day breaks 31)
OUTAGE_WORKERS = 6
HEADERS = {"User-Agent": "alberta-power-forecast"}


def _api_get(path: str, start: date, end: date) -> dict:
    resp = requests.get(
        f"{API_BASE}/{path}",
        params={"startDate": start.isoformat(), "endDate": end.isoformat()},
        headers={**HEADERS, "API-KEY": os.environ["AESO_API_KEY"]},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["return"]


def fetch_pool_price(start: date, end: date) -> pd.DataFrame:
    """Hourly pool price and AESO's short-horizon price forecast (CAD/MWh)."""
    rows = _api_get("poolprice-api/v1.1/price/poolPrice", start, end)["Pool Price Report"]
    df = pd.DataFrame(rows)
    return pd.DataFrame(
        {
            "hour_start_utc": pd.to_datetime(df["begin_datetime_utc"]),
            "pool_price": pd.to_numeric(df["pool_price"], errors="coerce"),
            "aeso_price_forecast": pd.to_numeric(df["forecast_pool_price"], errors="coerce"),
        }
    )


def fetch_load(start: date, end: date) -> pd.DataFrame:
    """Hourly Alberta internal load, actual and AESO forecast (MW)."""
    rows = _api_get("actualforecast-api/v1/load/albertaInternalLoad", start, end)[
        "Actual Forecast Report"
    ]
    df = pd.DataFrame(rows)
    return pd.DataFrame(
        {
            "hour_start_utc": pd.to_datetime(df["begin_datetime_utc"]),
            "load_actual": pd.to_numeric(df["alberta_internal_load"], errors="coerce"),
            "load_forecast": pd.to_numeric(df["forecast_alberta_internal_load"], errors="coerce"),
        }
    )


def fetch_gen_outages(start: date, end: date) -> pd.DataFrame:
    """Hourly outages and available capability (MW) for local days start to end - 1.

    `end` is exclusive for this API. Summed over gas/coal units (thermal) and over
    all units except wind and solar (dispatchable).
    """
    fuels = _api_get("aiesgencapacity-api/v1/AIESGenCapacity", start, end)
    df = pd.DataFrame([
        {"hour_start_utc": h["begin_datetime_utc"], "fuel": f["fuel_type"],
         "outage": h["outage_grouping"]["OP OUT"], "available": h["outage_grouping"]["AC"]}
        for f in fuels for h in f["Hours"]
    ])
    df["hour_start_utc"] = pd.to_datetime(df["hour_start_utc"])
    dispatchable = df[~df["fuel"].isin(["WIND", "SOLAR"])]
    thermal = dispatchable[dispatchable["fuel"].isin(["GAS", "COAL"])]
    return pd.DataFrame({
        "outage_thermal_mw": thermal.groupby("hour_start_utc")["outage"].sum(),
        "available_dispatchable_mw": dispatchable.groupby("hour_start_utc")["available"].sum(),
    }).reset_index()


def wind_solar_file_urls() -> dict[tuple[str, int], str]:
    """Scrape the AESO page for yearly file links, e.g. Wind_Data_2025-v5.csv."""
    html = requests.get(WIND_SOLAR_PAGE, headers=HEADERS, timeout=60).text
    urls = {}
    for path in set(re.findall(r'href="(/download/listedfiles/(?:Wind|Solar)_Data_[^"]+\.csv)"', html)):
        kind, year = re.search(r"(Wind|Solar)_Data_(\d{4})", path).groups()
        urls[(kind.lower(), int(year))] = "https://aeso.ca" + path
    return urls


def fetch_wind_solar_file(url: str) -> pd.DataFrame:
    """One yearly wind or solar file: forecast (min/opt/max), capacity, actual (MW)."""
    text = requests.get(url, headers=HEADERS, timeout=120).text
    df = pd.read_csv(io.StringIO(text))
    df.columns = df.columns.str.strip()
    return pd.DataFrame(
        {
            "hour_start_utc": pd.to_datetime(df["FORECAST_DATE_GMT"], format="mixed"),
            "forecast_min": pd.to_numeric(df["MIN"], errors="coerce"),
            "forecast_opt": pd.to_numeric(df["OPT"], errors="coerce"),
            "forecast_max": pd.to_numeric(df["MAX"], errors="coerce"),
            "capacity_mw": pd.to_numeric(df["MCR"], errors="coerce"),
            "actual": pd.to_numeric(df["ACTUAL"], errors="coerce"),
        }
    )


def _write(con, table: str, df: pd.DataFrame) -> None:
    df = df.dropna(subset=["hour_start_utc"]).drop_duplicates("hour_start_utc", keep="last")
    con.register("df", df)
    con.execute(f"create or replace table {table} as select * from df order by hour_start_utc")
    con.unregister("df")
    print(f"{table}: {len(df):,} rows, {df.hour_start_utc.min()} to {df.hour_start_utc.max()}")


def backfill() -> None:
    today = date.today()
    years = range(START_YEAR, today.year + 1)
    prices = [fetch_pool_price(date(y, 1, 1), min(date(y, 12, 31), today)) for y in years]
    loads = [fetch_load(date(y, 1, 1), min(date(y, 12, 31), today)) for y in years]

    starts = pd.date_range(date(START_YEAR, 1, 1), today, freq=f"{OUTAGE_MAX_DAYS}D").date
    with ThreadPoolExecutor(OUTAGE_WORKERS) as pool:  # ~60 slow requests; in parallel ~1 minute
        outages = list(pool.map(
            lambda s: fetch_gen_outages(s, min(s + timedelta(days=OUTAGE_MAX_DAYS), today + timedelta(days=1))),
            starts))

    files = wind_solar_file_urls()
    wind = [fetch_wind_solar_file(u) for (k, y), u in sorted(files.items()) if k == "wind" and y >= START_YEAR]
    solar = [fetch_wind_solar_file(u) for (k, y), u in sorted(files.items()) if k == "solar" and y >= START_YEAR]

    with connect() as con:
        _write(con, "raw_pool_price", pd.concat(prices))
        _write(con, "raw_load", pd.concat(loads))
        _write(con, "raw_wind", pd.concat(wind))
        _write(con, "raw_solar", pd.concat(solar))
        _write(con, "raw_gen_outages", pd.concat(outages))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["backfill"], default="backfill")
    parser.parse_args()
    backfill()


if __name__ == "__main__":
    main()
