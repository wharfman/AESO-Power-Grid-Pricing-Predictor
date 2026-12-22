"""Experiment: does recency (window or half-life weights) improve the spike classifier?

Hypothesis: the classifier over-predicts spikes since 2025 because it learns spike
frequency from 2022-23, when spikes were ~9x as common. Training on recent data
should lower its out-of-sample error and improve calibration.

Variants (one pre-chosen setting each, not tuned on test data):
  A current:      all history, unweighted
  B window_365:   last 365 days only
  C halflife_180: all history, weight halves every 180 days

Only the spike classifier changes; each variant goes through the same monthly
walk-forward splits and calibration-window threshold as the production backtest.

Pre-registered adoption rule (vs A), all out of sample:
  1. Error: Brier lower overall, and lower in 2025 and in 2026.
  2. Calibration: |mean P(spike) - spike rate| lower in 2025 and in 2026, and ECE lower overall.
  3. No regression: no year, no season (2023-26), and no season within 2025-26
     more than 5% worse on Brier.
  4. Rare-spike ranking: average precision in 2025 and 2026 no more than 5% lower.
If both B and C pass, the lower overall Brier wins. Otherwise A stays.

Run: python -m models.experiment_spike_recency   (~10 minutes)
Writes artifacts/spike_recency_predictions.parquet and docs/experiments/spike_recency.md.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from features.build import FEATURE_COLUMNS, build_features, load_market
from models import metrics
from models.backtest import monthly_splits
from models.train import fit_spike

VARIANTS = {
    "A current": {},
    "B window_365": {"window_days": 365},
    "C halflife_180": {"half_life_days": 180},
}
BASE = "A current"
TOLERANCE = 0.05
SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
           6: "summer", 7: "summer", 8: "summer", 9: "fall", 10: "fall", 11: "fall"}
PREDICTIONS_PATH = Path("artifacts/spike_recency_predictions.parquet")
REPORT_PATH = Path("docs/experiments/spike_recency.md")


def run(data: pd.DataFrame) -> pd.DataFrame:
    out = []
    for m, train, test in monthly_splits(data):
        frame = test[["spike"]].copy()
        for name, recency in VARIANTS.items():
            clf, threshold = fit_spike(train, recency)
            frame[f"p|{name}"] = clf.predict_proba(test[FEATURE_COLUMNS])[:, 1]
            frame[f"alert|{name}"] = (frame[f"p|{name}"] >= threshold).astype(int)
        out.append(frame)
        print(m, flush=True)
    return pd.concat(out)


def score(pred: pd.DataFrame, group: pd.Series) -> pd.DataFrame:
    rows = []
    for key, g in pred.groupby(group):
        for name in VARIANTS:
            p, alert = g[f"p|{name}"], g[f"alert|{name}"]
            precision, recall = metrics.spike_precision_recall(g["spike"], alert)
            rows.append({
                "group": key,
                "variant": name,
                "hours": len(g),
                "spike_rate": g["spike"].mean(),
                "mean_p": p.mean(),
                "rate_gap": abs(p.mean() - g["spike"].mean()),
                "brier": metrics.brier_score(g["spike"], p),
                "ece": metrics.calibration_error(g["spike"], p),
                "avg_precision": average_precision_score(g["spike"], p) if g["spike"].any() else np.nan,
                "precision": precision,
                "recall": recall,
            })
    return pd.DataFrame(rows)


def decide(by_year, by_season, by_recent_season, overall) -> dict[str, list[str]]:
    """Failed rule descriptions per candidate variant (empty list = passes)."""
    def val(table, group, variant, col):
        return table[(table.group == group) & (table.variant == variant)][col].iloc[0]

    failures = {}
    for v in [n for n in VARIANTS if n != BASE]:
        f = []
        if val(overall, "all", v, "brier") >= val(overall, "all", BASE, "brier"):
            f.append("1: overall Brier not lower")
        for y in (2025, 2026):
            if val(by_year, y, v, "brier") >= val(by_year, y, BASE, "brier"):
                f.append(f"1: {y} Brier not lower")
            if val(by_year, y, v, "rate_gap") >= val(by_year, y, BASE, "rate_gap"):
                f.append(f"2: {y} mean P(spike) vs rate gap not smaller")
            if val(by_year, y, v, "avg_precision") < (1 - TOLERANCE) * val(by_year, y, BASE, "avg_precision"):
                f.append(f"4: {y} average precision more than 5% lower")
        if val(overall, "all", v, "ece") >= val(overall, "all", BASE, "ece"):
            f.append("2: overall ECE not lower")
        for table, label in ((by_year, "year"), (by_season, "season"), (by_recent_season, "2025-26 season")):
            for g in table.group.unique():
                if val(table, g, v, "brier") > (1 + TOLERANCE) * val(table, g, BASE, "brier"):
                    f.append(f"3: {label} {g} Brier more than 5% worse")
        failures[v] = f
    return failures


def report(by_year, by_season, by_recent_season, overall, failures) -> str:
    cols = ["group", "variant", "spike_rate", "mean_p", "brier", "ece", "avg_precision", "precision", "recall"]

    def md(table):
        return table[cols].to_markdown(index=False, floatfmt=".4f")

    passing = [v for v, f in failures.items() if not f]
    winner = min(passing, key=lambda v: overall[overall.variant == v].brier.iloc[0]) if passing else BASE
    lines = ["# Experiment: spike classifier recency", "",
             (__doc__ or "").split("Run:")[0].strip(), "",
             "## Decision", ""]
    for v, f in failures.items():
        lines.append(f"- **{v}**: " + ("passes all rules" if not f else "fails: " + "; ".join(f)))
    lines += ["", f"**Adopted: {winner}**", "",
              "## Overall", "", md(overall), "",
              "## By year", "", md(by_year), "",
              "## By season (2023 to 2026)", "", md(by_season), "",
              "## By season, rare-spike regime (2025 to 2026)", "", md(by_recent_season), ""]
    return "\n".join(lines)


def main() -> None:
    data = build_features(load_market()).dropna(subset=["pool_price"])
    pred = run(data)
    PREDICTIONS_PATH.parent.mkdir(exist_ok=True)
    pred.to_parquet(PREDICTIONS_PATH)

    local = pred.index.tz_convert("America/Edmonton")
    season = pd.Series(local.month.map(SEASONS), index=pred.index)
    by_year = score(pred, pd.Series(local.year, index=pred.index))
    by_season = score(pred, season)
    recent = local.year >= 2025
    by_recent_season = score(pred[recent], season[recent])
    overall = score(pred, pd.Series("all", index=pred.index))
    failures = decide(by_year, by_season, by_recent_season, overall)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report(by_year, by_season, by_recent_season, overall, failures), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
