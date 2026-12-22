"""Live accuracy tracker: forecasts issued daily at local midnight, scored as prices settle."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data import ACTUAL, BAND, BASELINE, LAYOUT, MODEL, live_tracker
from models import metrics
from models.track import MAX_LATE_MINUTES, MIN_SCORED_DAYS, scorable

st.set_page_config(page_title="Live", layout="wide")
st.title("Live forecasts")
st.caption("Issued automatically at local midnight and stored unchanged; scored as each hour settles.")

live = live_tracker()
if live.empty:
    st.info("No live forecasts yet. The daily workflow writes them to the repository's data branch.")
    st.stop()

dates = sorted(live["date_local"].unique())
day_date = st.selectbox("Forecast day", dates[::-1], index=0)
day = live[live["date_local"] == day_date]

first = day.iloc[0]
if not first["inputs_complete"] or first["minutes_after_issue"] > MAX_LATE_MINUTES:
    st.warning(
        f"Not scored: created {first['minutes_after_issue']} min after issue"
        + ("" if first["inputs_complete"] else ", with missing inputs")
        + ". Shown for reference only."
    )

x = day["time_local"]
fig = go.Figure()
fig.add_trace(go.Scatter(x=x, y=day.p90, line={"width": 0}, showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=x, y=day.p10, fill="tonexty", fillcolor=BAND, line={"width": 0},
                         name="P10 to P90", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=x, y=day.p50, name="Forecast P50", line={"color": MODEL, "width": 2}))
fig.add_trace(go.Scatter(x=x, y=day.same_hour_yesterday, name="Same hour yesterday",
                         line={"color": BASELINE, "width": 2, "dash": "dash"}))
fig.add_trace(go.Scatter(x=x, y=day.pool_price, name="Actual (settled so far)",
                         line={"color": ACTUAL, "width": 2}, mode="lines+markers", marker={"size": 8}))
fig.update_layout(**LAYOUT, height=420, yaxis_title="Pool price ($/MWh)")
st.plotly_chart(fig, width="stretch")

st.subheader("Running accuracy")
scored = scorable(live)
n_days = scored["issue_time"].nunique() if not scored.empty else 0
if n_days == 0:
    st.info("Accuracy starts once on-time forecasts with complete inputs have settled.")
else:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Days scored", n_days)
    c2.metric("Model MAE ($/MWh)", f"{metrics.mae(scored.pool_price, scored.p50):.1f}")
    c3.metric("Same-hour-yesterday MAE", f"{metrics.mae(scored.pool_price, scored.same_hour_yesterday):.1f}")
    c4.metric("P10 to P90 coverage", f"{metrics.interval_coverage(scored.pool_price, scored.p10, scored.p90):.0%}")
    if n_days < MIN_SCORED_DAYS:
        st.caption(f"Early days: the pass/fail scorecard starts after {MIN_SCORED_DAYS} scored days.")

    daily = pd.DataFrame([
        {
            "day": d,
            "model MAE": metrics.mae(g.pool_price, g.p50),
            "same hour yesterday MAE": metrics.mae(g.pool_price, g.same_hour_yesterday),
            "coverage": metrics.interval_coverage(g.pool_price, g.p10, g.p90),
            "hours": len(g),
        }
        for d, g in scored.groupby("date_local")
    ])
    st.dataframe(daily.round(3), hide_index=True, width="stretch")

with st.expander("Forecast table"):
    st.dataframe(
        day[["time_local", "pool_price", "p10", "p50", "p90", "p_spike", "spike_alert",
             "same_hour_yesterday", "minutes_after_issue", "inputs_complete", "model_version"]],
        hide_index=True,
    )
