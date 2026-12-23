"""Live tracker loader and chart styling for the Streamlit app (app/live.py)."""

import os
from pathlib import Path
from urllib.error import HTTPError

import pandas as pd
import streamlit as st

TZ = "America/Edmonton"

# Series colors: the first three slots of a palette validated for color-vision deficiency.
MODEL, ACTUAL, BASELINE = "#257de0", "#f47230", "#00b894"
BAND = "rgba(37,125,224,0.14)"
NAVY, MUTED, GRID = "#13293d", "#5b6b7b", "#e6ebf1"

LAYOUT = {
    "template": "plotly_white",
    "font": {"family": "Inter, Segoe UI, sans-serif", "size": 13, "color": NAVY},
    "hovermode": "x unified",
    "margin": {"l": 8, "r": 8, "t": 8, "b": 8},
    "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0, "font": {"size": 13},
               "traceorder": "normal"},
    "xaxis": {"showgrid": False, "linecolor": GRID},
    "yaxis": {"gridcolor": GRID, "zeroline": False},
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(0,0,0,0)",
}

# Live tracker files live on the `data` branch (written by .github/workflows/forecast_daily.yml).
LIVE_DATA_URL = "https://raw.githubusercontent.com/wharfman/AESO-Power-Grid-Pricing-Predictor/data"
LIVE_START_MONTH = "2026-12"


@st.cache_data(ttl=600)
def live_tracker() -> pd.DataFrame:
    """All tracker months: local LIVE_DATA_DIR if present, else the data branch on GitHub."""
    local = Path(os.getenv("LIVE_DATA_DIR", "live_data")) / "tracker"
    months = pd.period_range(LIVE_START_MONTH, pd.Timestamp.now(tz=TZ).strftime("%Y-%m"), freq="M")
    frames = []
    for m in months:
        path = local / f"{m}.parquet"
        try:
            frames.append(pd.read_parquet(path if path.exists() else f"{LIVE_DATA_URL}/tracker/{m}.parquet"))
        except (HTTPError, FileNotFoundError):
            continue
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames).sort_index()
    df["time_local"] = df.index.tz_convert(TZ)
    df["date_local"] = df["issue_time"].dt.tz_convert(TZ).dt.date
    return df
