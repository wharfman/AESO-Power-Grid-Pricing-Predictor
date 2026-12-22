"""Experiment: do generator outages known at issue time improve the forecast?

Hypothesis: much of the error comes from supply shocks the model cannot see. The
thermal outage MW and available dispatchable capability at midnight (outages
often last days), and a supply cushion per target hour (available capability +
forecast wind + forecast solar - forecast load), should lower error, mostly on
spike hours.

Variants (same monthly walk-forward splits, calibration and spike recency):
  A current:  FEATURE_COLUMNS
  B outages:  FEATURE_COLUMNS + OUTAGE_FEATURES (all three, not tuned)

Leakage: AESO's outage record has no issue time, so every outage value is taken
from the hour before the issue time (tests/test_leakage.py).

Pre-registered adoption rule (B vs A), all out of sample, years 2023 to 2026:
  1. P50 MAE lower overall, and lower in at least 3 of the 4 years.
  2. Average pinball loss (P10, P50, P90) lower overall.
  3. Spike probability: Brier score lower overall, and average precision not lower overall.
  4. No regression: no year more than 5% worse on MAE, pinball loss or Brier score.
  5. Scorecard: no more FAIL checks than A.
Adopt B only if all pass.

Run: python -m models.experiment_outages   (~12 minutes)
Writes docs/experiments/outages.md.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import pandas as pd
from sklearn.metrics import average_precision_score

import models.train
from features.build import FEATURE_COLUMNS, OUTAGE_FEATURES, build_features, load_market
from models import metrics, scorecard
from models.backtest import score_by_year, walk_forward
from models.train import QUANTILES

VARIANTS = {"A current": FEATURE_COLUMNS, "B outages": FEATURE_COLUMNS + OUTAGE_FEATURES}
BASE, CANDIDATE = "A current", "B outages"
TOLERANCE = 0.05
REPORT_PATH = Path("docs/experiments/outages.md")


@contextmanager
def feature_set(columns: list[str]):
    """Train and predict with `columns` instead of FEATURE_COLUMNS (experiment only)."""
    saved = models.train.FEATURE_COLUMNS
    models.train.FEATURE_COLUMNS = columns
    try:
        yield
    finally:
        models.train.FEATURE_COLUMNS = saved


def summary(pred: pd.DataFrame) -> pd.DataFrame:
    """Per year and overall: MAE, average pinball loss, Brier, average precision."""
    year = pd.Series(pred.index.tz_convert("America/Edmonton").year, index=pred.index)
    rows = []
    for group, g in [*pred.groupby(year), ("all", pred)]:
        rows.append({
            "group": group,
            "mae": metrics.mae(g.pool_price, g.p50),
            "pinball_avg": sum(metrics.pinball_loss(g.pool_price, g[f"p{int(q * 100)}"], q) for q in QUANTILES) / 3,
            "brier": metrics.brier_score(g.spike, g.p_spike),
            "avg_precision": average_precision_score(g.spike, g.p_spike),
        })
    return pd.DataFrame(rows).set_index("group")


def decide(a: pd.DataFrame, b: pd.DataFrame, fails_a: int, fails_b: int) -> list[str]:
    """Failed rule descriptions for B (empty list = adopt)."""
    years = [y for y in a.index if y != "all"]
    f = []
    if b.mae["all"] >= a.mae["all"]:
        f.append("1: overall MAE not lower")
    if sum(b.mae[y] < a.mae[y] for y in years) < 3:
        f.append("1: MAE lower in fewer than 3 years")
    if b.pinball_avg["all"] >= a.pinball_avg["all"]:
        f.append("2: overall pinball loss not lower")
    if b.brier["all"] >= a.brier["all"]:
        f.append("3: overall Brier not lower")
    if b.avg_precision["all"] < a.avg_precision["all"]:
        f.append("3: overall average precision lower")
    for y in years:
        for col in ("mae", "pinball_avg", "brier"):
            if b[col][y] > (1 + TOLERANCE) * a[col][y]:
                f.append(f"4: {y} {col} more than 5% worse")
    if fails_b > fails_a:
        f.append(f"5: scorecard FAILs {fails_a} -> {fails_b}")
    return f


def main() -> None:
    data = build_features(load_market()).dropna(subset=["pool_price"])
    tables, fails, yearly = {}, {}, {}
    for name, columns in VARIANTS.items():
        print(f"--- {name}", flush=True)
        with feature_set(columns):
            pred = walk_forward(data)
        tables[name] = summary(pred)
        fails[name] = int((scorecard.scorecard(pred).result == "FAIL").sum())
        yearly[name] = score_by_year(pred).query("method == 'model (P50)'").drop(columns="method")

    failures = decide(tables[BASE], tables[CANDIDATE], fails[BASE], fails[CANDIDATE])
    both = pd.concat(tables, names=["variant"]).reset_index()
    lines = ["# Experiment: generator outages as features", "",
             (__doc__ or "").split("Run:")[0].strip(), "",
             "## Decision", "",
             f"- **{CANDIDATE}**: " + ("passes all rules" if not failures else "fails: " + "; ".join(failures)),
             f"- Scorecard FAILs: {BASE} {fails[BASE]}, {CANDIDATE} {fails[CANDIDATE]}", "",
             f"**Adopted: {CANDIDATE if not failures else BASE}**", "",
             "## Summary (overall and by year)", "",
             both.to_markdown(index=False, floatfmt=".4f"), "",
             "## Backtest metrics by year", ""]
    for name, t in yearly.items():
        lines += [f"### {name}", "", t.to_markdown(index=False, floatfmt=".4f"), ""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
