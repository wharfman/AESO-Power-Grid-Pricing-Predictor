"""Streamlit entry point: `streamlit run app/Home.py`."""

import streamlit as st

st.set_page_config(page_title="Alberta Power Forecast", layout="wide")
st.title("Alberta Power Price Forecast")
st.write("24-hour pool price forecast with P10/P50/P90 ranges and spike probability.")
st.info("Scaffold only. Pages are in the sidebar.")
