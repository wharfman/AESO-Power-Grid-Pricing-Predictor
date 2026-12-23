"""Experiment: a more stable spike alert threshold.

Hypothesis: the alert threshold maximizes F1 on the last 90 days. With spikes in about
2% of hours, that window holds few spike hours, so the threshold is noisy: across the
backtest months it ranges from 0.03 to 0.58, and in 2026 it sits at 0.03 to 0.08, so
alerts fire on hours the model itself rates unlikely. A threshold that depends less on
a handful of recent spikes should raise alert F1 in the rare-spike years.

Variants (one pre-chosen setting each, not tuned on test data):
  A current:      F1-maximizing threshold on the last 90 days
  B fixed_0.5:    alert when P(spike) >= 0.5 (more likely than not)
  C rate_matched: threshold set so the last 90 days would have had as many alerts as
                  spike hours
  D f1_180:       F1-maximizing threshold on the last 180 days

Only the alert threshold changes. Every variant uses the same production spike
classifier (recency weighting included) and the same monthly walk-forward splits as
the backtest, so P(spike), its Brier score and the cogeneration savings (which use
P(spike), not alerts) are identical across variants.

Pre-registered adoption rule (vs A), all out of sample:
  1. Rare-spike years: alert F1 higher in 2025 and in 2026.
  2. Scorecard: fewer FAILs of "Spike alert F1 vs persistence" across year and
     season groups than A.
  3. No regression: F1 no more than 5% lower in 2023, in 2024, or in any season
     (2023-26).
If several pass, the highest mean F1 over 2025 and 2026 wins. Otherwise A stays.

Run: python -m models.experiment_spike_threshold   (~5 minutes)
Writes docs/experiments/spike_threshold.md.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from features.build import FEATURE_COLUMNS, SPIKE_THRESHOLD, build_features, load_market
from models import baselines, metrics
from models.backtest import monthly_splits
from models.scorecard import SEASONS, _f1
from models.train import SPIKE_RECENCY, _fit_spike_classifier, best_spike_threshold

VARIANTS = ["A current", "B fixed_0.5", "C rate_matched", "D f1_180"]
BASE = "A current"
TOLERANCE = 0.05
REPORT_PATH = Path("docs/experiments/spike_threshold.md")


def rate_matched_threshold(is_spike, p_spike, default: float = 0.5) -> float:
    """Cutoff at which the share of hours alerted equals the share of spike hours."""
    rate = float(np.mean(is_spike))
    if rate == 0:
        return default
    return float(np.quantile(np.asarray(p_spike), 1 - rate, method="higher"))


def calibration_predictions(train: pd.DataFrame, days: int) -> tuple[pd.Series, np.ndarray]:
    """Spike flags and out-of-sample P(spike) for the last `days` of `train`, from a
    classifier fit without them (as models.train.fit_spike does with 90 days)."""
    cutoff = train.index.max() - pd.Timedelta(days=days)
    proper, calib = train[train.index <= cutoff], train[train.index > cutoff]
    p = _fit_spike_classifier(proper, SPIKE_RECENCY).predict_proba(calib[FEATURE_COLUMNS])[:, 1]
    return calib["spike"], p


def thresholds(train: pd.DataFrame) -> dict[str, float]:
    spike_90, p_90 = calibration_predictions(train, 90)
    spike_180, p_180 = calibration_predictions(train, 180)
    return {
        "A current": best_spike_threshold(spike_90, p_90),
        "B fixed_0.5": 0.5,
        "C rate_matched": rate_matched_threshold(spike_90, p_90),
        "D f1_180": best_spike_threshold(spike_180, p_180),
    }


def run(data: pd.DataFrame) -> pd.DataFrame:
    out = []
    for m, train, test in monthly_splits(data):
        p = _fit_spike_classifier(train, SPIKE_RECENCY).predict_proba(test[FEATURE_COLUMNS])[:, 1]
        persistence = baselines.same_hour_yesterday(test) > SPIKE_THRESHOLD  # as in the scorecard
        frame = test[["spike"]].assign(persistence=persistence, p_spike=p)
        for name, t in thresholds(train).items():
            frame[f"threshold|{name}"] = t
            frame[f"alert|{name}"] = (p >= t).astype(int)
        out.append(frame)
        print(m, {k: round(v, 3) for k, v in thresholds_of(frame).items()}, flush=True)
    return pd.concat(out)


def thresholds_of(frame: pd.DataFrame) -> dict[str, float]:
    return {v: frame[f"threshold|{v}"].iloc[0] for v in VARIANTS}


def score(pred: pd.DataFrame, group: pd.Series) -> pd.DataFrame:
    rows = []
    for key, g in pred.groupby(group):
        persistence_f1 = _f1(g["spike"], g["persistence"])
        for name in VARIANTS:
            alert = g[f"alert|{name}"]
            precision, recall = metrics.spike_precision_recall(g["spike"], alert)
            f1 = _f1(g["spike"], alert)
            rows.append({
                "group": key,
                "variant": name,
                "spike_rate": g["spike"].mean(),
                "alert_rate": alert.mean(),
                "mean_threshold": g[f"threshold|{name}"].mean(),
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "persistence_f1": persistence_f1,
                "beats_persistence": f1 > persistence_f1 if g["spike"].any() else np.nan,
            })
    return pd.DataFrame(rows)


def decide(by_year: pd.DataFrame, by_season: pd.DataFrame) -> dict[str, list[str]]:
    """Failed rule descriptions per candidate variant (empty list = passes)."""
    def val(table, group, variant, col):
        return table[(table.group == group) & (table.variant == variant)][col].iloc[0]

    def persistence_fails(variant):
        both = pd.concat([by_year, by_season])
        judged = both[(both.variant == variant) & both.beats_persistence.notna()]
        return int((~judged.beats_persistence.astype(bool)).sum())

    failures = {}
    for v in [n for n in VARIANTS if n != BASE]:
        f = []
        for y in (2025, 2026):
            if val(by_year, y, v, "f1") <= val(by_year, y, BASE, "f1"):
                f.append(f"1: {y} F1 not higher")
        if persistence_fails(v) >= persistence_fails(BASE):
            f.append(f"2: {persistence_fails(v)} persistence FAILs, not fewer than {persistence_fails(BASE)}")
        for table, groups, label in ((by_year, (2023, 2024), "year"), (by_season, by_season.group.unique(), "season")):
            for g in groups:
                if val(table, g, v, "f1") < (1 - TOLERANCE) * val(table, g, BASE, "f1"):
                    f.append(f"3: {label} {g} F1 more than 5% lower")
        failures[v] = f
    return failures


def report(by_year, by_season, overall, failures) -> str:
    cols = ["group", "variant", "spike_rate", "alert_rate", "mean_threshold", "precision", "recall", "f1",
            "persistence_f1"]

    def md(table):
        return table[cols].to_markdown(index=False, floatfmt=".4f")

    passing = [v for v, f in failures.items() if not f]
    recent = by_year[by_year.group.isin([2025, 2026])].groupby("variant").f1.mean()
    winner = max(passing, key=lambda v: recent[v]) if passing else BASE
    lines = ["# Experiment: spike alert threshold", "",
             (__doc__ or "").split("Run:")[0].strip(), "",
             "## Decision", ""]
    for v, f in failures.items():
        lines.append(f"- **{v}**: " + ("passes all rules" if not f else "fails: " + "; ".join(f)))
    lines += ["", f"**Adopted: {winner}**", "",
              "## Overall", "", md(overall), "",
              "## By year", "", md(by_year), "",
              "## By season (2023 to 2026)", "", md(by_season), ""]
    return "\n".join(lines)


def main() -> None:
    data = build_features(load_market()).dropna(subset=["pool_price"])
    pred = run(data)
    local = pred.index.tz_convert("America/Edmonton")
    by_year = score(pred, pd.Series(local.year, index=pred.index))
    by_season = score(pred, pd.Series(local.month.map(SEASONS), index=pred.index))
    overall = score(pred, pd.Series("all", index=pred.index))
    failures = decide(by_year, by_season)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report(by_year, by_season, overall, failures), encoding="utf-8")
    print(REPORT_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
