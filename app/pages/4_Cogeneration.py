"""Cogeneration and load page.

User inputs: site load, turbine range, heat rate, gas price (monthly Alberta market
price, one value, or own daily AECO CSV), flexible load. Shows: the hourly plan for a day (generate / buy / sell /
shift) and dollars saved by following the forecast vs the baseline and vs perfect foresight.
"""

from dataclasses import replace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data import ACTUAL, BASELINE, LAYOUT, MODEL, all_forecasts
from decision.dispatch import DEFAULT_GAS, DEFAULT_SITE
from decision.savings import compare_strategies, plans, summarize
from decision.spark_spread import fuel_cost, gas_by_hour, monthly_gas_daily, read_daily_gas

st.set_page_config(page_title="Cogeneration", layout="wide")
st.title("Cogeneration and Load")
st.caption("Each day's plan uses only that day's midnight forecast; plans are settled at "
           "actual pool prices. Backtest days, then live forecasts.")

d = DEFAULT_SITE
with st.sidebar:
    st.header("Site")
    load = st.number_input("Site load (MW)", 0.0, value=float(d.site_load_mw), step=5.0)
    tmin = st.number_input("Turbine minimum, must-run (MW)", 0.0, value=float(d.turbine_min_mw),
                           step=5.0)
    tmax = st.number_input("Turbine maximum (MW)", 0.0, value=float(d.turbine_max_mw), step=5.0)
    heat_rate = st.number_input("Heat rate (GJ/MWh)", 0.0, value=d.heat_rate_gj_per_mwh, step=0.5)
    vom = st.number_input("Variable O&M ($/MWh)", 0.0, value=d.vom_per_mwh, step=1.0)
    flex = st.number_input("Flexible load (MW)", 0.0, value=float(d.flexible_load_mw), step=5.0)
    shift_hours = st.number_input("Hours of flexible load to move per day", 0, 12,
                                  value=d.shift_hours)
    st.header("Gas")
    monthly = st.radio("Gas price", ["Monthly Alberta market price", "Fixed"]) != "Fixed"
    gas_fixed = st.number_input("Fixed gas price ($/GJ)", 0.0, value=DEFAULT_GAS, step=0.1,
                                disabled=monthly)
    upload = st.file_uploader("Own daily AECO prices (CSV: date, price)", type="csv",
                              help="Gas day starts 08:00 Alberta time. Days in the file replace "
                                   "the price chosen above.")
try:
    site = replace(d, site_load_mw=load, turbine_min_mw=tmin, turbine_max_mw=tmax,
                   heat_rate_gj_per_mwh=heat_rate, vom_per_mwh=vom, flexible_load_mw=flex,
                   shift_hours=int(shift_hours))
    daily_gas = read_daily_gas(upload) if upload else None
except ValueError as e:
    st.error(str(e))
    st.stop()


pred = all_forecasts()
local = pred.index.tz_convert("America/Edmonton")
if monthly:
    gas = gas_by_hour(pred.index, monthly_gas_daily(max(local.date)), gas_fixed)
    st.caption("Gas: monthly Alberta market price (NIT, from NGX) published by the Government "
               "of Alberta (Monthly reference price calculations, Open Government Licence - "
               "Alberta). Months not yet published use the latest one.")
else:
    gas = pd.Series(gas_fixed, index=pred.index)
if daily_gas is not None:
    from_file = gas_by_hour(pred.index, daily_gas, float("nan"))
    gas = from_file.fillna(gas)
    st.caption(f"Daily gas file: {len(daily_gas)} days, "
               f"{from_file.notna().mean():.0%} of hours priced from it.")

# --- One day's plan -------------------------------------------------------------
st.subheader("Plan for a day")
dates = sorted(set(local.date))
day_date = st.date_input("Day", value=dates[-1], min_value=dates[0], max_value=dates[-1])
day = pred[local.date == day_date]
day_gas = gas[day.index]
plan = plans(site, day, day_gas)["forecast"]
fuel = fuel_cost(site.heat_rate_gj_per_mwh, day_gas, site.vom_per_mwh)
x = day.index.tz_convert("America/Edmonton")

c1, c2, c3 = st.columns(3)
c1.metric("Hours at turbine max", int((plan.generation_mw == site.turbine_max_mw).sum()))
c2.metric("Net pool energy (MWh, + bought)", f"{plan.net_import_mw.sum():,.0f}")
c3.metric("Fuel cost ($/MWh)", f"{fuel.mean():.1f}")

fig = go.Figure()
fig.add_trace(go.Scatter(x=x, y=fuel, name="Fuel cost (generate above this)",
                         line={"color": "#666666", "width": 2, "dash": "dot"}))
fig.add_trace(go.Scatter(x=x, y=day.p50, name="Forecast P50", line={"color": MODEL, "width": 2}))
fig.add_trace(go.Scatter(x=x, y=day.pool_price, name="Actual", line={"color": ACTUAL, "width": 2},
                         mode="lines+markers", marker={"size": 8}))
fig.update_layout(**LAYOUT, height=360, yaxis_title="$/MWh")
st.plotly_chart(fig, width="stretch")

pos = go.Figure(go.Bar(x=x, y=plan.net_import_mw, marker_color=MODEL, name="Pool position",
                       hovertemplate="%{y:,.0f} MW<extra></extra>"))
pos.update_layout(**LAYOUT, height=220, showlegend=False,
                  yaxis_title="MW (+ buy, − sell)")
st.plotly_chart(pos, width="stretch")


def action(row) -> str:
    turbine = "Generate at max" if row.generation_mw == site.turbine_max_mw else "Turbine at min"
    trade = f"buy {row.net_import_mw:,.0f} MW" if row.net_import_mw >= 0 else \
        f"sell {-row.net_import_mw:,.0f} MW"
    shift = ", shift load out" if row.shifted_mw < 0 else \
        ", take shifted load" if row.shifted_mw > 0 else ""
    return f"{turbine}, {trade}{shift}"


table = pd.DataFrame({"hour": x.strftime("%H:%M"), "action": plan.apply(action, axis=1).to_numpy(),
                      "P50": day.p50.round(2).to_numpy(), "P(> $200)": day.p_spike.round(3).to_numpy(),
                      "fuel cost": fuel.round(2).to_numpy(), "actual": day.pool_price.round(2).to_numpy()})
st.dataframe(table, hide_index=True, width="stretch")

# --- Value of the forecast --------------------------------------------------------
st.subheader("Value of the forecast")
settled = sorted(set(local[pred.pool_price.notna()].date))
start, end = st.slider("Period", min_value=settled[0], max_value=settled[-1],
                       value=(settled[0], settled[-1]))
period = pred[(local.date >= start) & (local.date <= end)]
costs = compare_strategies(site, period, gas)
s = summarize(costs)

c1, c2, c3 = st.columns(3)
c1.metric("Saved vs same-hour-yesterday plan", f"${s.saved_vs_baseline:,.0f}")
c2.metric("Share of perfect-foresight savings", "n/a" if pd.isna(s.share_of_perfect)
          else f"{s.share_of_perfect:.0%}")
c3.metric("Perfect foresight would save", f"${s.baseline - s.perfect:,.0f}")

cum = (costs["baseline"].to_numpy()[:, None] - costs[["forecast", "perfect"]]).cumsum()
cx = cum.index.tz_convert("America/Edmonton")
sav = go.Figure()
sav.add_trace(go.Scatter(x=cx, y=cum.perfect, name="Perfect foresight (upper bound)",
                         line={"color": ACTUAL, "width": 2}))
sav.add_trace(go.Scatter(x=cx, y=cum.forecast, name="Our forecast",
                         line={"color": MODEL, "width": 2}))
sav.add_hline(y=0, line={"color": BASELINE, "width": 2, "dash": "dash"},
              annotation_text="same-hour-yesterday plan", annotation_position="bottom right")
sav.update_layout(**LAYOUT, height=360, yaxis_title="Cumulative $ saved vs baseline",
                  yaxis_tickprefix="$")
st.plotly_chart(sav, width="stretch")

by_year = costs.groupby(cx.year).apply(summarize)
by_year.index.name = "year"
st.dataframe(by_year.rename(columns={
    "forecast": "cost: our forecast", "baseline": "cost: baseline", "perfect": "cost: perfect",
    "saved_vs_baseline": "saved vs baseline", "share_of_perfect": "share of perfect",
}).style.format({c: "${:,.0f}" for c in ["cost: our forecast", "cost: baseline",
                                          "cost: perfect", "saved vs baseline"]}
                | {"share of perfect": "{:.0%}"}), width="stretch")

with st.expander("How the plan is made"):
    st.markdown(f"""
- **Turbine:** run at maximum when the price signal is above fuel cost
  (heat rate × gas + O&M), otherwise at the must-run minimum. Surplus is sold to
  the pool; a shortfall is bought.
- **Flexible load:** each day, {site.flexible_load_mw:g} MW moves out of the
  {site.shift_hours} riskiest hours into the {site.shift_hours} cheapest others.
- **Price signal:** our forecast uses P50 for the turbine and spike probability to
  pick hours to leave; the baseline uses the same hour yesterday for both; perfect
  foresight uses actual prices (the most any plan of this form can save).
- Every plan pays actual pool prices and the same gas price for each hour. Costs are energy only:
  no transmission, demand charges, carbon (TIER) or steam value.
""")
