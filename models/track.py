"""Public accuracy tracker: stored live forecasts joined with settled prices.

Writes <LIVE_DATA_DIR>/tracker/YYYY-MM.parquet (by local month of the target hour),
keeping unsettled hours (no price yet) so the app can show today's forecast. A
month file is rewritten only when its content changed. Then runs the scorecard on
scorable hours: settled, complete inputs, and created within MAX_LATE_MINUTES of
issue (late catch-up runs see fresher wind forecasts than a midnight forecast would).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from features.build import SPIKE_THRESHOLD, load_market
from features.calendar import TZ
from ingest.live import live_dir
from models import scorecard

MAX_LATE_MINUTES = 180  # forecasts created later than this after issue are shown but not scored
MIN_SCORED_DAYS = 30


def load_forecasts(root: Path) -> pd.DataFrame:
    files = sorted((root / "forecasts").glob("*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in files]).sort_index() if files else pd.DataFrame()


def join_actuals(forecasts: pd.DataFrame, prices: pd.Series) -> pd.DataFrame:
    """Add settled pool_price and spike (NaN where not settled yet)."""
    out = forecasts.copy()
    out["pool_price"] = prices.reindex(out.index).to_numpy()
    out["spike"] = (out["pool_price"] > SPIKE_THRESHOLD).astype(float).where(out["pool_price"].notna())
    return out


def write_months(tracker: pd.DataFrame, root: Path) -> list[Path]:
    written = []
    month = tracker.index.tz_convert(TZ).strftime("%Y-%m")
    for m, g in tracker.groupby(month):
        path = root / "tracker" / f"{m}.parquet"
        if path.exists() and pd.read_parquet(path).equals(g):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        g.to_parquet(path)
        written.append(path)
    return written


def run(root: Path | None = None) -> pd.DataFrame:
    root = root or live_dir()
    forecasts = load_forecasts(root)
    if forecasts.empty:
        print("no stored forecasts yet")
        return forecasts
    tracker = join_actuals(forecasts, load_market()["pool_price"])
    for path in write_months(tracker, root):
        print(f"updated {path}")
    scored = scorable(tracker)
    days = scored["issue_time"].nunique() if not scored.empty else 0
    print(f"{tracker['issue_time'].nunique()} forecast days, {days} scorable "
          f"(settled, complete inputs, created within {MAX_LATE_MINUTES} min of issue)")
    if days >= MIN_SCORED_DAYS:
        print(scorecard.summarize(scorecard.scorecard(scored.astype({"spike": int}))))
    else:
        print(f"scorecard waits for {MIN_SCORED_DAYS} scorable days")
    return tracker


def scorable(tracker: pd.DataFrame) -> pd.DataFrame:
    """Settled hours of forecasts that were on time and had every key input."""
    ok = (tracker["pool_price"].notna() & tracker["inputs_complete"]
          & (tracker["minutes_after_issue"] <= MAX_LATE_MINUTES))
    return tracker[ok]


if __name__ == "__main__":
    run()
