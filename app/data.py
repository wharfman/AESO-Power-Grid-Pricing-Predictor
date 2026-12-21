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
