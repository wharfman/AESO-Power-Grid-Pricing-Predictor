"""Export the tables the Power BI report reads to powerbi/data/*.csv.

Run from the repo root after a backtest: python powerbi/export.py
Times are written twice: UTC (join key) and Alberta local (display), both without offsets.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

from app.data import all_forecasts
from decision.dispatch import DEFAULT_GAS, DEFAULT_SITE
from decision.savings import compare_strategies, plans
from features.build import load_market
from features.calendar import TZ

OUT = Path("powerbi/data")


def _with_times(df: pd.DataFrame) -> pd.DataFrame:
    local = df.index.tz_convert(TZ)
    out = df.copy()
    out.insert(0, "hour_start_utc", df.index.tz_localize(None))
    out.insert(1, "time_local", local.tz_localize(None))
    out.insert(2, "date_local", local.date)
    out.insert(3, "hour_ending", local.hour + 1)
    for col in out.columns:
        if isinstance(out[col].dtype, pd.DatetimeTZDtype):
            out[col] = out[col].dt.tz_localize(None)
    return out.reset_index(drop=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tables = {"market": load_market(), "forecasts": all_forecasts()}

    pred = tables["forecasts"]
    settled = pred[pred["pool_price"].notna()]
    costs = compare_strategies(DEFAULT_SITE, settled, DEFAULT_GAS).add_prefix("cost_")
    plan = plans(DEFAULT_SITE, settled, DEFAULT_GAS)["forecast"]
    tables["cogeneration"] = plan[["generation_mw", "net_import_mw", "shifted_mw"]].join(costs)

    for name, df in tables.items():
        _with_times(df).to_csv(OUT / f"{name}.csv", index=False, float_format="%.4f")
        print(f"wrote {OUT / name}.csv ({len(df):,} rows)")
    for name in ["backtest_metrics.csv", "scorecard.csv"]:
        shutil.copy(Path("artifacts") / name, OUT / name)
        print(f"wrote {OUT / name}")
    print(f"cogeneration uses the default site {DEFAULT_SITE} and gas ${DEFAULT_GAS}/GJ")


if __name__ == "__main__":
    main()
