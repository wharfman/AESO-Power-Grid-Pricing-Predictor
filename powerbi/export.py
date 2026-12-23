"""Export the tables the Power BI report reads to powerbi/data/*.csv.

Run from the repo root after a backtest: python powerbi/export.py
The report covers the walk-forward backtest only; live forecasts are in the Streamlit app.
Times are written as UTC (join key) and Alberta local (display), both without offsets.
`shift_<strategy>` is -1 / 0 / +1: whether that strategy's plan moves flexible load
out of / into the hour (DEFAULT_SITE.shift_hours per day). The report's DAX
multiplies it by the flexible-load slider; everything else is computed in DAX.
`gas_monthly` is the hour's $/GJ from the monthly Alberta market price (the report's
default gas price; a fixed slider value is the alternative).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from decision.dispatch import DEFAULT_GAS, DEFAULT_SITE
from decision.savings import compare_strategies, plans, summarize
from decision.spark_spread import gas_by_hour, monthly_gas_daily
from features.calendar import TZ

OUT = Path("powerbi/data")
FORECAST_COLUMNS = ["issue_time", "p10", "p50", "p90", "p_spike", "spike_alert", "pool_price",
                    "same_hour_yesterday", "same_hour_last_week"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pred = pd.read_parquet("artifacts/backtest_predictions.parquet")[FORECAST_COLUMNS]
    local = pred.index.tz_convert(TZ)
    gas = gas_by_hour(pred.index, monthly_gas_daily(max(local.date)), DEFAULT_GAS)
    for name, plan in plans(DEFAULT_SITE, pred, DEFAULT_GAS).items():
        pred[f"shift_{name}"] = np.sign(plan["shifted_mw"]).astype(int)

    out = pred.assign(issue_time=pred["issue_time"].dt.tz_localize(None), gas_monthly=gas)
    out.insert(0, "hour_start_utc", pred.index.tz_localize(None))
    out.insert(1, "time_local", local.tz_localize(None))
    out.insert(2, "date_local", local.date)
    out.insert(3, "hour_ending", local.hour + 1)
    out.to_csv(OUT / "forecasts.csv", index=False)
    print(f"wrote {OUT / 'forecasts.csv'} ({len(out):,} rows)")

    for name in ["backtest_metrics.csv", "scorecard.csv"]:
        shutil.copy(Path("artifacts") / name, OUT / name)
        print(f"wrote {OUT / name}")

    for label, g in [("monthly gas (report default)", gas), (f"fixed gas ${DEFAULT_GAS:g}/GJ", DEFAULT_GAS)]:
        s = summarize(compare_strategies(DEFAULT_SITE, pred, g))
        print(f"parity check, default sliders, {label}: saved vs baseline "
              f"${s.saved_vs_baseline:,.0f}, perfect foresight ${s.baseline - s.perfect:,.0f}, "
              f"share {s.share_of_perfect:.1%}")


if __name__ == "__main__":
    main()
