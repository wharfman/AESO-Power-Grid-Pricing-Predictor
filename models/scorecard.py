"""Pass/fail benchmarks for backtest predictions, by year, season and local hour.

Bars are minimums for a usable model (see docs/model_card.md):
- P50 must beat the best naive baseline (same hour yesterday / last week),
  overall and on spike hours.
- P10-P90 must cover 80% +/- 3 pts, with ~10% (7-13%) of hours outside each edge.
- Spike probability must beat the trailing 90-day spike rate (known at issue
  time) on Brier score, stay within +/-25% of the actual rate on average, rank
  spike hours at least 3x better than random (average precision / rate), and its
  alerts must beat "spike same hour yesterday" on F1.

Run on saved predictions: python -m models.scorecard
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from features.build import SPIKE_THRESHOLD
from models import metrics

PREDICTIONS_PATH = Path("artifacts/backtest_predictions.parquet")
SCORECARD_PATH = Path("artifacts/scorecard.csv")
TZ = "America/Edmonton"
SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
           6: "summer", 7: "summer", 8: "summer", 9: "fall", 10: "fall", 11: "fall"}


@dataclass(frozen=True)
class Check:
    value: Callable[[pd.DataFrame], float]
    lo: float = -np.inf
    hi: float = np.inf
    strict_lo: bool = False  # True: value must be > lo, not >= lo
    needs_spikes: bool = False
    by_hour: bool = False  # also checked for each local hour of day

    @property
    def target(self) -> str:
        if np.isinf(self.hi):
            return f"{'>' if self.strict_lo else '>='} {self.lo:g}"
        return f"{self.lo:g} to {self.hi:g}"

    def judge(self, v: float) -> str:
        if v is None or np.isnan(v):
            return "N/A"
        above = v > self.lo if self.strict_lo else v >= self.lo
        return "PASS" if above and v <= self.hi else "FAIL"


def _mae_skill(g: pd.DataFrame) -> float:
    if g.empty:
        return np.nan
    best = min(metrics.mae(g.pool_price, g.same_hour_yesterday), metrics.mae(g.pool_price, g.same_hour_last_week))
    return 1 - metrics.mae(g.pool_price, g.p50) / best if best > 0 else np.nan


def _f1(is_spike, alert) -> float:
    p, r = metrics.spike_precision_recall(is_spike, alert)
    p, r = np.nan_to_num(p), np.nan_to_num(r)
    return 2 * p * r / (p + r) if p + r else 0.0


CHECKS: dict[str, Check] = {
    "P50 MAE skill vs best baseline": Check(_mae_skill, lo=0, strict_lo=True),
    "Spike-hour P50 MAE skill vs best baseline": Check(
        lambda g: _mae_skill(g[g.spike == 1]), lo=0, strict_lo=True, needs_spikes=True),
    "P10-P90 coverage": Check(
        lambda g: metrics.interval_coverage(g.pool_price, g.p10, g.p90), lo=0.77, hi=0.83, by_hour=True),
    "Share below P10": Check(lambda g: float((g.pool_price < g.p10).mean()), lo=0.07, hi=0.13),
    "Share above P90": Check(lambda g: float((g.pool_price > g.p90).mean()), lo=0.07, hi=0.13),
    "Spike Brier skill vs trailing rate": Check(
        lambda g: 1 - metrics.brier_score(g.spike, g.p_spike) / metrics.brier_score(g.spike, g.spike_rate_trailing_90d),
        lo=0, strict_lo=True, needs_spikes=True),
    "Spike mean P / actual rate": Check(
        lambda g: g.p_spike.mean() / g.spike.mean(), lo=0.75, hi=1.25, needs_spikes=True),
    "Spike average precision lift": Check(
        lambda g: average_precision_score(g.spike, g.p_spike) / g.spike.mean(), lo=3, needs_spikes=True),
    "Spike alert F1 vs persistence": Check(
        lambda g: _f1(g.spike, g.spike_alert) - _f1(g.spike, g.same_hour_yesterday > SPIKE_THRESHOLD),
        lo=0, strict_lo=True, needs_spikes=True),
}


def scorecard(pred: pd.DataFrame) -> pd.DataFrame:
    """One row per check and group: value, target, PASS / FAIL / N/A."""
    local = pred.index.tz_convert(TZ)
    groupings = {
        "year": pd.Series(local.year, index=pred.index),
        "season": pd.Series(local.month.map(SEASONS), index=pred.index),
        "hour": pd.Series(local.hour, index=pred.index),
    }
    rows = []
    for by, keys in groupings.items():
        for key, g in pred.groupby(keys):
            for name, check in CHECKS.items():
                if by == "hour" and not check.by_hour:
                    continue
                value = np.nan if check.needs_spikes and g.spike.sum() == 0 else float(check.value(g))
                rows.append({"check": name, "by": by, "group": key, "value": value,
                             "target": check.target, "result": check.judge(value)})
    return pd.DataFrame(rows)


def summarize(card: pd.DataFrame) -> str:
    lines = ["Scorecard (PASS / groups checked)"]
    for (name, by), g in card.groupby(["check", "by"], sort=False):
        judged = g[g.result != "N/A"]
        passed = int((judged.result == "PASS").sum())
        fails = ", ".join(f"{k} ({v:.3g})" for k, v in zip(judged[judged.result == "FAIL"].group,
                                                           judged[judged.result == "FAIL"].value))
        mark = "n/a " if judged.empty else ("ok  " if passed == len(judged) else "FAIL")
        lines.append(f"  {mark} {name:<42} by {by:<6} {passed:>2}/{len(judged):<2} target {g.target.iloc[0]:<10}"
                     + (f"  failing: {fails}" if fails else ""))
    judged = card[card.result != "N/A"]
    verdict = "ALL PASS" if (judged.result == "PASS").all() else f"{(judged.result == 'FAIL').sum()} FAILS"
    lines.append(f"Verdict: {verdict}")
    return "\n".join(lines)


def main() -> None:
    card = scorecard(pd.read_parquet(PREDICTIONS_PATH))
    card.to_csv(SCORECARD_PATH, index=False)
    print(summarize(card))


if __name__ == "__main__":
    main()
