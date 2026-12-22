"""Walk-forward backtest (never a random split).

Each month is forecast by a model trained only on target hours before that month
(expanding window, at least 12 months). Results are reported by year, since price
levels shift a lot between years (2025 averaged ~30% below 2024).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from features.build import SPIKE_THRESHOLD, build_features, load_market
from models import baselines, metrics, scorecard
from models.train import QUANTILES, fit, predict

PREDICTIONS_PATH = Path("artifacts/backtest_predictions.parquet")
METRICS_PATH = Path("artifacts/backtest_metrics.csv")
MIN_TRAIN_MONTHS = 12


def monthly_splits(data: pd.DataFrame):
    """Yield (month, train, test): each test month with all earlier months as training data."""
    month = data["issue_time"].dt.tz_convert("America/Edmonton").dt.strftime("%Y-%m")
    for m in sorted(month.unique())[MIN_TRAIN_MONTHS:]:
        yield m, data[month < m], data[month == m]


def walk_forward(data: pd.DataFrame) -> pd.DataFrame:
    out = []
    for m, train, test in monthly_splits(data):
        preds = predict(fit(train), test)
        out.append(test[["issue_time", "horizon_h", "pool_price", "spike"]].join(preds))
        print(f"{m}: trained on {len(train):,}, tested {len(test):,}, "
              f"band adjust {preds.interval_adjust.iloc[0]:+.1f}, spike threshold {preds.spike_threshold.iloc[0]:.3f}")
    result = pd.concat(out)
    test_rows = data.loc[result.index]
    result["same_hour_yesterday"] = baselines.same_hour_yesterday(test_rows)
    result["same_hour_last_week"] = baselines.same_hour_last_week(test_rows)
    # Spike reference known at issue time: spike rate over the 90 days before it.
    trailing = data["spike"].rolling(90 * 24, min_periods=30 * 24).mean()
    asof = result["issue_time"] - pd.Timedelta(hours=1)
    result["spike_rate_trailing_90d"] = trailing.reindex(asof).to_numpy()
    return result


def score_by_year(pred: pd.DataFrame) -> pd.DataFrame:
    rows = []
    year = pred.index.tz_convert("America/Edmonton").year
    for y, g in pred.groupby(year):
        y_true = g["pool_price"]
        for name, point in [("model (P50)", g["p50"]), ("same hour yesterday", g["same_hour_yesterday"]),
                            ("same hour last week", g["same_hour_last_week"])]:
            is_model = name.startswith("model")
            spike_pred = g["spike_alert"] == 1 if is_model else point > SPIKE_THRESHOLD
            precision, recall = metrics.spike_precision_recall(g["spike"], spike_pred)
            rows.append({
                "year": y,
                "method": name,
                "hours": len(g),
                "mae": metrics.mae(y_true, point),
                "pinball_avg": (sum(metrics.pinball_loss(y_true, g[f"p{int(q*100)}"], q) for q in QUANTILES) / 3
                                if is_model else metrics.pinball_loss(y_true, point, 0.5)),
                "p10_p90_coverage": metrics.interval_coverage(y_true, g["p10"], g["p90"]) if is_model else None,
                "spike_hours": int(g["spike"].sum()),
                "spike_precision": precision,
                "spike_recall": recall,
                "spike_brier": metrics.brier_score(g["spike"], g["p_spike"]) if is_model else None,
            })
    return pd.DataFrame(rows)


def score_live_forecasts():
    """Compare stored forecasts with settled prices and append to the tracker (phase 2)."""
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-live", action="store_true")
    args = parser.parse_args()
    if args.score_live:
        score_live_forecasts()
        return
    data = build_features(load_market()).dropna(subset=["pool_price"])
    pred = walk_forward(data)
    table = score_by_year(pred)
    PREDICTIONS_PATH.parent.mkdir(exist_ok=True)
    pred.to_parquet(PREDICTIONS_PATH)
    table.to_csv(METRICS_PATH, index=False)
    with pd.option_context("display.width", 200, "display.precision", 3):
        print(table)
    card = scorecard.scorecard(pred)
    card.to_csv(scorecard.SCORECARD_PATH, index=False)
    print(scorecard.summarize(card))


if __name__ == "__main__":
    main()
