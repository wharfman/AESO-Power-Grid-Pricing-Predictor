"""Cached loaders for app pages. Run from the repo root: streamlit run app/Home.py"""

import pandas as pd
import streamlit as st

TZ = "America/Edmonton"
MODEL, ACTUAL, BASELINE, BAND = "#257de0", "#f47230", "#00b894", "rgba(132,185,243,0.35)"
LAYOUT = {
    "template": "simple_white",
    "hovermode": "x unified",
    "margin": {"l": 10, "r": 10, "t": 30, "b": 10},
    "legend": {"orientation": "h", "y": 1.08, "x": 0},
    "yaxis": {"showgrid": True, "gridcolor": "#eeeeee"},
}


@st.cache_data
def backtest_predictions() -> pd.DataFrame:
    df = pd.read_parquet("artifacts/backtest_predictions.parquet")
    df["time_local"] = df.index.tz_convert(TZ)
    df["date_local"] = df["time_local"].dt.date
    return df


@st.cache_data
def backtest_metrics() -> pd.DataFrame:
    return pd.read_csv("artifacts/backtest_metrics.csv")


# Live tracker files live on the `data` branch (written by .github/workflows/forecast_daily.yml).
LIVE_DATA_URL = "https://raw.githubusercontent.com/wharfman/AESO-Power-Grid-Pricing-Predictor/data"
LIVE_START_MONTH = "2026-12"


@st.cache_data(ttl=600)
def live_tracker() -> pd.DataFrame:
    """All tracker months: local LIVE_DATA_DIR if present, else the data branch on GitHub."""
    import os
    from pathlib import Path
    from urllib.error import HTTPError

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


FORECAST_COLUMNS = ["issue_time", "p10", "p50", "p90", "p_spike", "spike_alert", "pool_price",
                    "same_hour_yesterday", "same_hour_last_week"]


@st.cache_data(ttl=600)
def all_forecasts() -> pd.DataFrame:
    """Backtest predictions, replaced by live forecasts where both exist (column `source`)."""
    back = backtest_predictions()[FORECAST_COLUMNS].assign(source="backtest")
    live = live_tracker()
    if live.empty:
        return back
    live = live[FORECAST_COLUMNS].assign(source="live")
    return pd.concat([back[~back.index.isin(live.index)], live]).sort_index()
