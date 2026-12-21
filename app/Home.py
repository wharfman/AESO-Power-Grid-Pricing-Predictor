"""Streamlit entry point: `streamlit run app/Home.py` from the repo root."""

import streamlit as st

st.set_page_config(page_title="Alberta Power Forecast", layout="wide")
st.title("Alberta Power Price Forecast")
st.write(
    "Day-ahead forecast of the Alberta pool price with P10/P50/P90 ranges and the "
    "probability that price exceeds $200/MWh, built for gas-fired and oil sands power users."
)
st.markdown(
    "- **Forecast**: walk-forward backtest forecasts for any day since 2023\n"
    "- **Accuracy**: results by year against simple baselines"
)
