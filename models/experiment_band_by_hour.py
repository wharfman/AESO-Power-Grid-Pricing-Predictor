"""Experiment: per-hour conformal band adjustment.

Hypothesis: one band adjustment for all hours over-covers quiet overnight hours
(~85%) and under-covers the evening peak (76.6% at 7 p.m.). Calibrating each local
hour of day separately on the same 90-day window should even out coverage by hour.

Variants (same quantile model fits each month; only the adjustment differs):
  A global:   one adjustment for every hour (current)
  B per_hour: one adjustment per local hour, ~90 calibration rows each

Pre-registered adoption rule (B vs A), all out of sample:
  1. Fixes the problem: fewer local hours outside 77-83% coverage, and a smaller
     worst-hour |coverage - 80%|.
  2. No new failures: coverage, share below P10 and share above P90 add no FAIL
     by year or by season (scorecard bars).
  3. Not just wider: mean band width (P90 - P10) overall at most 5% wider.
  4. Quantile accuracy: mean P10/P90 pinball loss not worse overall, and at most
     2% worse in any year.
Adopt B only if all pass.

Run: python -m models.experiment_band_by_hour   (~6 minutes)
Writes docs/experiments/band_by_hour.md.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from features.build import FEATURE_COLUMNS, build_features, load_market
from models import metrics
from models.backtest import monthly_splits
from models.scorecard import CHECKS, SEASONS
from models.train import QUANTILES, band_adjustment, finalize_quantiles, fit_quantiles_calibrated

VARIANTS = {"A global": False, "B per_hour": True}
BASE, CANDIDATE = "A global", "B per_hour"
INTERVAL_CHECKS = ["P10-P90 coverage", "Share below P10", "Share above P90"]
REPORT_PATH = Path("docs/experiments/band_by_hour.md")


def run(data: pd.DataFrame) -> pd.DataFrame:
    out = []
    for m, train, test in monthly_splits(data):
        models, calib, q_calib = fit_quantiles_calibrated(train)
        raw = np.column_stack([models[q].predict(test[FEATURE_COLUMNS]) for q in QUANTILES])
        frame = test[["pool_price", "hour_local"]].copy()
        for name, by_hour in VARIANTS.items():
            adjust = band_adjustment(calib, q_calib[:, 0], q_calib[:, 2], by_hour=by_hour)
            q = finalize_quantiles(raw.copy(), test["hour_local"].to_numpy(), adjust)
            frame[f"p10|{name}"], frame[f"p90|{name}"] = q[:, 0], q[:, 2]
        out.append(frame)
        print(m, flush=True)
    return pd.concat(out)


def variant_frame(pred: pd.DataFrame, name: str) -> pd.DataFrame:
    return pred[["pool_price", "hour_local"]].assign(p10=pred[f"p10|{name}"], p90=pred[f"p90|{name}"])


def score(pred: pd.DataFrame, keys: pd.Series) -> pd.DataFrame:
    rows = []
    for name in VARIANTS:
        v = variant_frame(pred, name)
        for key, g in v.groupby(keys):
            row = {"group": key, "variant": name}
            for check in INTERVAL_CHECKS:
                row[check] = CHECKS[check].value(g)
                row[f"{check} result"] = CHECKS[check].judge(row[check])
            row["mean width"] = float((g.p90 - g.p10).mean())
            row["pinball P10/P90"] = (metrics.pinball_loss(g.pool_price, g.p10, 0.1)
                                      + metrics.pinball_loss(g.pool_price, g.p90, 0.9)) / 2
            rows.append(row)
    return pd.DataFrame(rows)


def decide(tables: dict[str, pd.DataFrame]) -> list[str]:
    def col(table, variant, c):
        t = tables[table]
        return t[t.variant == variant].set_index("group")[c]

    f = []
    cov_a, cov_b = col("hour", BASE, "P10-P90 coverage"), col("hour", CANDIDATE, "P10-P90 coverage")
    fails_a = int((col("hour", BASE, "P10-P90 coverage result") == "FAIL").sum())
    fails_b = int((col("hour", CANDIDATE, "P10-P90 coverage result") == "FAIL").sum())
    if fails_b >= fails_a:
        f.append(f"1: hours outside 77-83% not fewer ({fails_b} vs {fails_a})")
    if (cov_b - 0.8).abs().max() >= (cov_a - 0.8).abs().max():
        f.append("1: worst-hour coverage gap not smaller")
    for table in ("year", "season"):
        for check in INTERVAL_CHECKS:
            a, b = col(table, BASE, f"{check} result"), col(table, CANDIDATE, f"{check} result")
            new = [str(g) for g in b.index if b[g] == "FAIL" and a[g] != "FAIL"]
            if new:
                f.append(f"2: new {check} FAIL by {table}: {', '.join(new)}")
    width_a, width_b = col("all", BASE, "mean width").iloc[0], col("all", CANDIDATE, "mean width").iloc[0]
    if width_b > 1.05 * width_a:
        f.append(f"3: mean width {width_b / width_a - 1:+.1%}")
    pin_a, pin_b = col("all", BASE, "pinball P10/P90").iloc[0], col("all", CANDIDATE, "pinball P10/P90").iloc[0]
    if pin_b > pin_a:
        f.append("4: overall P10/P90 pinball worse")
    ya, yb = col("year", BASE, "pinball P10/P90"), col("year", CANDIDATE, "pinball P10/P90")
    for y in ya.index:
        if yb[y] > 1.02 * ya[y]:
            f.append(f"4: {y} pinball {yb[y] / ya[y] - 1:+.1%}")
    return f


def report(tables: dict[str, pd.DataFrame], failures: list[str]) -> str:
    cols = ["group", "variant", *INTERVAL_CHECKS, "mean width", "pinball P10/P90"]
    lines = ["# Experiment: per-hour band adjustment", "",
             (__doc__ or "").split("Run:")[0].strip(), "",
             "## Decision", "",
             f"- **{CANDIDATE}**: " + ("passes all rules" if not failures else "fails: " + "; ".join(failures)),
             "", f"**Adopted: {CANDIDATE if not failures else BASE}**", ""]
    for name, title in [("all", "Overall"), ("year", "By year"), ("season", "By season"), ("hour", "By local hour")]:
        lines += [f"## {title}", "", tables[name][cols].to_markdown(index=False, floatfmt=".3f"), ""]
    return "\n".join(lines)


def main() -> None:
    data = build_features(load_market()).dropna(subset=["pool_price"])
    pred = run(data)
    local = pred.index.tz_convert("America/Edmonton")
    tables = {
        "all": score(pred, pd.Series("all", index=pred.index)),
        "year": score(pred, pd.Series(local.year, index=pred.index)),
        "season": score(pred, pd.Series(local.month.map(SEASONS), index=pred.index)),
        "hour": score(pred, pred["hour_local"]),
    }
    failures = decide(tables)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report(tables, failures), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
