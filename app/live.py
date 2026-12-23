"""Live forecast dashboard: `streamlit run app/live.py` from the repo root.

Forecasts are issued at local midnight by .github/workflows/forecast_daily.yml, stored
unchanged on the `data` branch, and scored as each hour's price settles.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data import ACTUAL, BAND, BASELINE, LAYOUT, MODEL, MUTED, live_tracker
from features.build import SPIKE_THRESHOLD
from models import metrics
from models.track import MAX_LATE_MINUTES, MIN_SCORED_DAYS, scorable

st.set_page_config(page_title="Alberta Power | Live forecast", page_icon=":material/bolt:", layout="wide")

st.markdown(
    """
<style>
.block-container {padding-top: 1.5rem; max-width: 1320px;}
header[data-testid="stHeader"] {background: transparent;}
.hero {background: linear-gradient(120deg, #13293d 0%, #1d4469 100%); color: #fff;
       border-radius: 14px; padding: 22px 28px; margin-bottom: 4px;}
.hero h1 {color: #fff; font-size: 1.7rem; font-weight: 700; margin: 0; padding: 0;}
.hero p {color: #c5d1dd; margin: 6px 0 0 0; font-size: 0.95rem;}
.pill {display: inline-block; border-radius: 999px; padding: 3px 12px; font-size: 0.8rem;
       font-weight: 600; margin-right: 8px;}
.pill-ok {background: #e3f6ee; color: #0b6b47;}
.pill-warn {background: #fdf0e3; color: #8a4b08;}
.pill-info {background: #e8f0fb; color: #1d4f91;}
.kpi {background: #fff; border: 1px solid #e3e8ef; border-radius: 12px; padding: 16px 18px;
      box-shadow: 0 1px 2px rgba(19,41,61,0.06); height: 100%;}
.kpi-label {color: #5b6b7b; font-size: 0.8rem; font-weight: 600; text-transform: uppercase;
            letter-spacing: 0.04em;}
.kpi-value {color: #13293d; font-size: 1.75rem; font-weight: 700; margin-top: 4px;}
.kpi-note {color: #5b6b7b; font-size: 0.85rem; margin-top: 2px;}
.card-title {color: #13293d; font-size: 1.05rem; font-weight: 700; margin-bottom: 0;}
.card-sub {color: #5b6b7b; font-size: 0.88rem; margin: 2px 0 8px 0;}
.footer {color: #5b6b7b; font-size: 0.82rem; margin-top: 12px;}
[class*="st-key-card"] {background: #fff; border-radius: 12px; border-color: #e3e8ef;
                        box-shadow: 0 1px 2px rgba(19,41,61,0.06);}
</style>
""",
    unsafe_allow_html=True,
)


def kpi(col, label: str, value: str, note: str = "") -> None:
    col.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div>'
                 f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
                 unsafe_allow_html=True)


def pct(x: float) -> str:
    return f"{x:.1%}" if x < 0.1 else f"{x:.0%}"


def card_header(title: str, sub: str) -> None:
    st.markdown(f'<div class="card-title">{title}</div><div class="card-sub">{sub}</div>',
                unsafe_allow_html=True)


def money(x: float) -> str:
    return "–" if pd.isna(x) else f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


live = live_tracker()
if live.empty:
    st.markdown('<div class="hero"><h1>Alberta pool price: live forecast</h1>'
                '<p>No live forecasts yet. The daily workflow writes them to the repository\'s '
                'data branch.</p></div>', unsafe_allow_html=True)
    st.stop()

# ---- Header: title, status, day picker -------------------------------------------------
dates = sorted(live["date_local"].unique())[::-1]
head, pick = st.columns([3, 1], vertical_alignment="bottom")
with pick:
    day_date = st.selectbox("Forecast day", dates, format_func=lambda d: d.strftime("%a %d %b %Y"))
    if st.button("Refresh data", icon=":material/refresh:", width="stretch"):
        st.cache_data.clear()
        st.rerun()

day = live[live["date_local"] == day_date].copy()
day["he"] = [f"HE{h + 1:02d}" for h in day["hour_local"]]
first = day.iloc[0]
on_time = first["minutes_after_issue"] <= MAX_LATE_MINUTES
settled = day[day["pool_price"].notna()]

if on_time and first["inputs_complete"]:
    status = '<span class="pill pill-ok">Scored: on time, complete inputs</span>'
else:
    why = [f"created {first['minutes_after_issue']} min after issue"] if not on_time else []
    why += [] if first["inputs_complete"] else ["missing inputs"]
    status = f'<span class="pill pill-warn">Not scored: {", ".join(why)}</span>'
through = f"prices settled through {settled['he'].iloc[-1]}" if len(settled) else "no prices settled yet"
with head:
    st.markdown(
        f'<div class="hero"><h1>Alberta pool price: live forecast</h1>'
        f'<p>Day-ahead forecast issued at midnight for every hour of '
        f'{day_date.strftime("%A %d %B %Y")}, stored unchanged and scored as prices settle.</p>'
        f'<p style="margin-top:12px">{status}<span class="pill pill-info">{len(settled)} of '
        f'{len(day)} hours settled</span><span class="pill pill-info">{through}</span></p></div>',
        unsafe_allow_html=True,
    )

# ---- Day figures -------------------------------------------------------------------------
peak = day.loc[day["p50"].idxmax()]
c1, c2, c3, c4 = st.columns(4)
kpi(c1, "Forecast peak (P50)", money(peak["p50"]), f"at {peak['he']}, range {money(peak['p10'])} to {money(peak['p90'])}")
kpi(c2, "Forecast average (P50)", money(day["p50"].mean()),
    f"settled average so far {money(settled['pool_price'].mean())}" if len(settled) else "no settled hours yet")
if len(settled):
    kpi(c3, "Forecast error so far", money(metrics.mae(settled.pool_price, settled.p50)),
        f"same hour yesterday: {money(metrics.mae(settled.pool_price, settled.same_hour_yesterday))}")
else:
    kpi(c3, "Forecast error so far", "–", "average miss per settled hour")
kpi(c4, f"Spike risk (> ${SPIKE_THRESHOLD:.0f})", pct(day["p_spike"].max()),
    f"highest hour; {int(day['spike_alert'].sum())} alert hours")

st.write("")

# ---- Price chart -----------------------------------------------------------------------
with st.container(border=True, key="card_price"):
    card_header("Forecast vs settled price, $/MWh",
                "P50 is the middle forecast. About 8 in 10 hours should settle inside the shaded "
                "P10 to P90 range. Same hour yesterday is the simple guess the model has to beat.")
    x = day["he"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=day.p90, mode="lines", line={"width": 0}, showlegend=False,
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=day.p10, mode="lines", fill="tonexty", fillcolor=BAND, line={"width": 0},
                             name="P10 to P90 range", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=day.p50, name="Forecast (P50)", mode="lines", line={"color": MODEL, "width": 3},
                             hovertemplate="$%{y:.2f}"))
    fig.add_trace(go.Scatter(x=x, y=day.same_hour_yesterday, name="Same hour yesterday", mode="lines",
                             line={"color": BASELINE, "width": 2.5, "dash": "dash"},
                             hovertemplate="$%{y:.2f}"))
    fig.add_trace(go.Scatter(x=x, y=day.pool_price, name="Settled price", mode="lines+markers",
                             line={"color": ACTUAL, "width": 3},
                             marker={"size": 9, "line": {"color": "#fff", "width": 2}},
                             hovertemplate="$%{y:.2f}"))
    fig.update_layout(**LAYOUT, height=420, yaxis_title="$/MWh", yaxis_tickprefix="$")
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})

# ---- Spike probability and track record --------------------------------------------------
left, right = st.columns(2)
with left, st.container(border=True, height="stretch", key="card_spike"):
    threshold = first["spike_threshold"]
    card_header(f"Chance of a price spike (> ${SPIKE_THRESHOLD:.0f}/MWh)",
                f"Hours above the dashed line ({threshold:.0%}) raise a spike alert.")
    fig = go.Figure(go.Bar(x=day["he"], y=day["p_spike"], marker={"color": MODEL, "cornerradius": 4},
                           name="Spike chance", hovertemplate="%{y:.1%}"))
    fig.add_hline(y=threshold, line={"color": MUTED, "dash": "dash", "width": 1.5})
    fig.update_layout(**LAYOUT, height=300, yaxis_tickformat=".1%" if day["p_spike"].max() < 0.1 else ".0%",
                      showlegend=False)
    fig.update_xaxes(tickangle=0, dtick=2)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})

scored = scorable(live)
n_days = scored["issue_time"].nunique() if not scored.empty else 0
daily = pd.DataFrame([
    {
        "Day": d.strftime("%d %b"),
        "Hours scored": len(g),
        "Forecast MAE": metrics.mae(g.pool_price, g.p50),
        "Same hour yesterday MAE": metrics.mae(g.pool_price, g.same_hour_yesterday),
        "Inside P10 to P90": metrics.interval_coverage(g.pool_price, g.p10, g.p90),
    }
    for d, g in scored.groupby("date_local")
])
with right, st.container(border=True, height="stretch", key="card_record"):
    card_header("Track record, all live days",
                "Average miss per hour ($/MWh) on scored days: lower is better.")
    if n_days == 0:
        st.info("Scoring starts once an on-time forecast with complete inputs has settled. "
                f"Forecasts created more than {MAX_LATE_MINUTES} minutes after midnight are "
                "shown but not scored.", icon=":material/hourglass_top:")
    else:
        fig = go.Figure([
            go.Bar(x=daily["Day"], y=daily["Forecast MAE"], name="Forecast", marker_color=MODEL,
                   hovertemplate="$%{y:.2f}"),
            go.Bar(x=daily["Day"], y=daily["Same hour yesterday MAE"], name="Same hour yesterday",
                   marker_color=BASELINE, hovertemplate="$%{y:.2f}"),
        ])
        fig.update_layout(**LAYOUT, height=300, barmode="group", yaxis_tickprefix="$",
                          bargap=0.3, bargroupgap=0.08)
        fig.update_xaxes(tickangle=0)
        fig.update_traces(marker_cornerradius=4)
        st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})

if n_days:
    c1, c2, c3, c4 = st.columns(4)
    model_mae = metrics.mae(scored.pool_price, scored.p50)
    base_mae = metrics.mae(scored.pool_price, scored.same_hour_yesterday)
    kpi(c1, "Days scored", f"{n_days}",
        f"scorecard after {MIN_SCORED_DAYS} days" if n_days < MIN_SCORED_DAYS else "scorecard active")
    kpi(c2, "Forecast error (MAE)", money(model_mae), "all scored hours")
    kpi(c3, "Same hour yesterday", money(base_mae), f"forecast error is {abs(1 - model_mae / base_mae):.0%} "
        + ("lower" if model_mae <= base_mae else "higher"))
    kpi(c4, "Inside P10 to P90", f"{metrics.interval_coverage(scored.pool_price, scored.p10, scored.p90):.0%}",
        "target 80%")
    st.write("")

# ---- Tables ----------------------------------------------------------------------------
money_col = st.column_config.NumberColumn(format="$%.2f")
with st.container(border=True, key="card_hours"):
    card_header(f"Hour by hour, {day_date.strftime('%a %d %b')}",
                "A dash means the hour has not settled yet. Error = settled minus forecast.")
    table = pd.DataFrame({
        "Hour": day["he"],
        "Forecast P10": day["p10"],
        "Forecast P50": day["p50"],
        "Forecast P90": day["p90"],
        "Settled price": day["pool_price"],
        "Error": day["pool_price"] - day["p50"],
        "Same hour yesterday": day["same_hour_yesterday"],
        "Spike chance": day["p_spike"],
        "Spike alert": day["spike_alert"].astype(bool),
    })
    money_cols = ["Forecast P10", "Forecast P50", "Forecast P90", "Settled price", "Error",
                  "Same hour yesterday"]
    table[money_cols] = table[money_cols].map(money)  # text, so unsettled hours show a dash
    st.dataframe(
        table, hide_index=True, width="stretch", height=35 * len(table) + 38,
        column_config={
            **{c: st.column_config.TextColumn(alignment="right") for c in money_cols},
            "Spike chance": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
        },
    )

if n_days:
    with st.container(border=True, key="card_days"):
        card_header("Scored days", "One row per scored forecast day, newest first.")
        st.dataframe(
            daily.iloc[::-1], hide_index=True, width="stretch",
            column_config={
                "Forecast MAE": money_col,
                "Same hour yesterday MAE": money_col,
                "Inside P10 to P90": st.column_config.NumberColumn(format="percent"),
            },
        )

st.markdown(
    f'<div class="footer">Source: AESO pool price, load and wind/solar forecasts. Model '
    f'{first["model_version"]}, trained on hours up to '
    f'{first["last_training_hour"].tz_convert("America/Edmonton"):%d %b %H:%M} local. '
    f'Forecasts more than {MAX_LATE_MINUTES} minutes late or with missing inputs are shown '
    f'but not scored. Backtest results and cogeneration savings are in the Power BI report.</div>',
    unsafe_allow_html=True,
)
