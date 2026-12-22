"""Hourly snapshots of AESO's rolling forecasts, so we keep what was known when.

AESO's 7-day wind and solar reports roll forward (about 9 days kept), the load
forecast is replaced as it updates, and the generator outage plan (outages and
available capability) changes as outages are reported. Each run saves one immutable file per source,
stamped with its capture time:

    <LIVE_DATA_DIR>/snapshots/<source>/YYYY/MM/DD/HHMM.parquet

Only hours at or after the snapshot are kept (forecasts, not history), which keeps
each file a few KB. Report timestamps are Alberta local time, hour beginning
(same convention as the yearly AESO files).
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

from ingest.aeso import API_BASE, HEADERS, fetch_gen_outages

load_dotenv()

TZ = "America/Edmonton"
REPORT_URL = "http://ets.aeso.ca/Market/Reports/Manual/Operations/prodweb_reports/wind_solar_forecast/{kind}_rpt_longterm.csv"
SOURCES = ("wind", "solar", "load", "outages")


def live_dir() -> Path:
    return Path(os.getenv("LIVE_DATA_DIR", "live_data"))


def parse_wind_solar_report(text: str) -> pd.DataFrame:
    """7-day report CSV -> hour_start_utc, forecast_min/opt/max, capacity_mw (MW)."""
    df = pd.read_csv(io.StringIO(text))
    df.columns = df.columns.str.strip()
    local = pd.to_datetime(df["Forecast Transaction Date"])
    # Fall-back day repeats 01:00 local: the first occurrence is daylight time, the repeat standard time.
    is_dst = ~local.duplicated(keep="first").to_numpy()
    utc = pd.DatetimeIndex(local).tz_localize(TZ, ambiguous=is_dst, nonexistent="shift_forward").tz_convert("UTC")
    return pd.DataFrame(
        {
            "hour_start_utc": utc,
            "forecast_min": pd.to_numeric(df["Min"], errors="coerce"),
            "forecast_opt": pd.to_numeric(df["Most Likely"], errors="coerce"),
            "forecast_max": pd.to_numeric(df["Max"], errors="coerce"),
            "capacity_mw": pd.to_numeric(df["MCR"], errors="coerce"),
        }
    )


def fetch_wind_solar(kind: str) -> pd.DataFrame:
    text = requests.get(REPORT_URL.format(kind=kind), headers=HEADERS, timeout=60).text
    return parse_wind_solar_report(text)


def fetch_load_forecast(now: pd.Timestamp) -> pd.DataFrame:
    """AESO load forecast from today to 2 days ahead (local dates)."""
    local = now.tz_convert(TZ)
    resp = requests.get(
        f"{API_BASE}/actualforecast-api/v1/load/albertaInternalLoad",
        params={"startDate": local.date().isoformat(),
                "endDate": (local + pd.Timedelta(days=2)).date().isoformat()},
        headers={**HEADERS, "API-KEY": os.environ["AESO_API_KEY"]},
        timeout=60,
    )
    resp.raise_for_status()
    df = pd.DataFrame(resp.json()["return"]["Actual Forecast Report"])
    return pd.DataFrame(
        {
            "hour_start_utc": pd.to_datetime(df["begin_datetime_utc"]).dt.tz_localize("UTC"),
            "load_forecast": pd.to_numeric(df["forecast_alberta_internal_load"], errors="coerce"),
        }
    )


def fetch_outage_plan(now: pd.Timestamp) -> pd.DataFrame:
    """AESO's current outage plan from today to 2 days ahead (local dates)."""
    today = now.tz_convert(TZ).date()
    df = fetch_gen_outages(today, today + pd.Timedelta(days=3))
    return df.assign(hour_start_utc=df["hour_start_utc"].dt.tz_localize("UTC"))


def snapshot(now: pd.Timestamp | None = None, root: Path | None = None) -> dict[str, pd.DataFrame]:
    """Fetch all sources, save each as an immutable snapshot file, and return them."""
    now = (now or pd.Timestamp.now(tz="UTC")).floor("min")
    root = root or live_dir()
    frames = {"wind": fetch_wind_solar("wind"), "solar": fetch_wind_solar("solar"),
              "load": fetch_load_forecast(now), "outages": fetch_outage_plan(now)}
    for source, df in frames.items():
        df = df[df["hour_start_utc"] >= now.floor("h")].dropna(subset=["hour_start_utc"])
        df = df.assign(snapshot_utc=now)
        path = root / "snapshots" / source / now.strftime("%Y/%m/%d/%H%M.parquet")
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            df.to_parquet(path, index=False)
        frames[source] = df
        print(f"{source}: {len(df)} hours, {df.hour_start_utc.min()} to {df.hour_start_utc.max()} -> {path}")
    return frames


if __name__ == "__main__":
    snapshot()
