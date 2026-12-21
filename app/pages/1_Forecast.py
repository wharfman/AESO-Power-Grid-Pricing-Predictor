"""Day-ahead forecast for a selected day: P10 to P90 band, P50, actual and baseline."""

import plotly.graph_objects as go
import streamlit as st

from app.data import ACTUAL, BAND, BASELINE, LAYOUT, MODEL, backtest_predictions
from models.metrics import mae

st.set_page_config(page_title="Forecast", layout="wide")
st.title("Forecast")
st.caption("Backtest forecasts: each day issued at local midnight using only data known then.")

pred = backtest_predictions()
dates = sorted(pred["date_local"].unique())
day_date = st.date_input("Day", value=dates[-1], min_value=dates[0], max_value=dates[-1])
day = pred[pred["date_local"] == day_date]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Model MAE ($/MWh)", f"{mae(day.pool_price, day.p50):.1f}")
c2.metric("Same-hour-yesterday MAE", f"{mae(day.pool_price, day.same_hour_yesterday):.1f}")
c3.metric("Spike hours (> $200)", int(day.spike.sum()))
c4.metric("Spike alerts", int(day.spike_alert.sum()))

x = day["time_local"]
fig = go.Figure()
fig.add_trace(go.Scatter(x=x, y=day.p90, line={"width": 0}, showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=x, y=day.p10, fill="tonexty", fillcolor=BAND, line={"width": 0},
                         name="P10 to P90", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=x, y=day.p50, name="Forecast P50", line={"color": MODEL, "width": 2}))
fig.add_trace(go.Scatter(x=x, y=day.same_hour_yesterday, name="Same hour yesterday",
                         line={"color": BASELINE, "width": 2, "dash": "dash"}))
fig.add_trace(go.Scatter(x=x, y=day.pool_price, name="Actual", line={"color": ACTUAL, "width": 2},
                         mode="lines+markers", marker={"size": 8}))
fig.update_layout(**LAYOUT, height=420, yaxis_title="Pool price ($/MWh)")
st.plotly_chart(fig, width="stretch")

st.subheader("Probability price exceeds $200/MWh")
spike = go.Figure(go.Bar(x=x, y=day.p_spike, marker_color=MODEL, name="P(spike)",
                         hovertemplate="%{y:.0%}<extra></extra>"))
threshold = day.spike_threshold.iloc[0]
spike.add_hline(y=threshold, line={"color": "#666666", "width": 1, "dash": "dot"},
                annotation_text=f"alert threshold {threshold:.0%}", annotation_position="top left")
spike.update_layout(**LAYOUT, height=220, yaxis_tickformat=".0%", yaxis_range=[0, 1], showlegend=False)
st.plotly_chart(spike, width="stretch")

with st.expander("Table"):
    st.dataframe(
        day[["time_local", "pool_price", "p10", "p50", "p90", "p_spike", "spike_alert",
             "same_hour_yesterday"]].round(
            {"pool_price": 2, "p10": 2, "p50": 2, "p90": 2, "p_spike": 3, "same_hour_yesterday": 2}
        ),
        hide_index=True,
    )
