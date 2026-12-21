"""Backtest accuracy by year against simple baselines."""

import plotly.graph_objects as go
import streamlit as st

from app.data import BASELINE, LAYOUT, MODEL, backtest_metrics

st.set_page_config(page_title="Accuracy", layout="wide")
st.title("Accuracy")
st.caption(
    "Walk-forward backtest: each month forecast by a model trained only on earlier data. "
    "MAPE is not used because many hours settle at $0."
)

m = backtest_metrics()
colors = {"model (P50)": MODEL, "same hour yesterday": BASELINE, "same hour last week": "#f2a600"}

fig = go.Figure()
for method, color in colors.items():
    d = m[m.method == method]
    fig.add_trace(go.Bar(x=d.year.astype(str), y=d.mae, name=method, marker_color=color,
                         hovertemplate="%{y:.1f} $/MWh"))
fig.update_layout(**LAYOUT, barmode="group", bargap=0.3, bargroupgap=0.05, height=380,
                  yaxis_title="MAE ($/MWh)")
fig.update_layout(hovermode="x")
st.subheader("Mean absolute error by year")
st.plotly_chart(fig, width="stretch")

st.subheader("All metrics")
st.dataframe(m.round(3), hide_index=True)
st.markdown(
    "- **P10 to P90 coverage** should be about 80%. Each month the band is widened or narrowed "
    "by conformal calibration on the last 90 days of training data.\n"
    "- **Spike precision and recall** use the model's alert threshold, chosen each month on the "
    "same 90 days to maximize F1. **Spike Brier** scores the probabilities without a threshold "
    "(lower is better)."
)
