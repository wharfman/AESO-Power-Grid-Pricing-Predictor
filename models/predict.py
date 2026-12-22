"""Issue and store today's forecast (P10/P50/P90, spike probability and alert).

A forecast is due once per local day, issued at local midnight. Run any time
after SETTLE_MARGIN past midnight: if today's forecast is already stored, this does
nothing, so the scheduler can safely run twice a day to cover both UTC offsets.

Inputs for the target day come from a fresh snapshot of AESO's live forecasts
(also archived by ingest.live). Training and price features use only hours that
started before the issue time, even when the run is late. Each forecast is stored
once, as <LIVE_DATA_DIR>/forecasts/YYYY-MM-DD.parquet, and never overwritten.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pandas as pd

from features.build import SPIKE_THRESHOLD, build_features, load_market
from features.calendar import TZ
from ingest.live import live_dir, snapshot
from models import baselines
from models.train import fit, predict

SETTLE_MARGIN = pd.Timedelta(minutes=15)  # let the last hour before midnight settle
KEY_INPUTS = ["load_forecast", "wind_forecast", "solar_forecast", "price_last", "price_mean_24h"]


def due_issue_time(now: pd.Timestamp, issued: set[pd.Timestamp]) -> pd.Timestamp | None:
    """Today's local-midnight issue time (UTC) if it is due and not yet issued."""
    issue = now.tz_convert(TZ).normalize().tz_convert("UTC")
    if now < issue + SETTLE_MARGIN or issue in issued:
        return None
    return issue


def _forecast_path(issue: pd.Timestamp, root: Path) -> Path:
    return root / "forecasts" / f"{issue.tz_convert(TZ).date().isoformat()}.parquet"


def issued_times(root: Path) -> set[pd.Timestamp]:
    return {pd.Timestamp(p.stem, tz=TZ).tz_convert("UTC") for p in (root / "forecasts").glob("*.parquet")}


def store_forecast(forecast: pd.DataFrame, issue: pd.Timestamp, root: Path) -> Path:
    path = _forecast_path(issue, root)
    if path.exists():
        raise FileExistsError(f"forecast already stored, never overwritten: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    forecast.to_parquet(path)
    return path


def build_live_market(hist: pd.DataFrame, load: pd.DataFrame, wind: pd.DataFrame,
                      solar: pd.DataFrame, issue: pd.Timestamp) -> pd.DataFrame:
    """Settled history before `issue`, plus the target day's hours filled from live forecasts."""
    end = (issue.tz_convert(TZ) + pd.Timedelta(hours=36)).normalize().tz_convert("UTC")  # next local midnight
    target = pd.date_range(issue, end, freq="h", inclusive="left")
    market = hist[hist.index < issue].reindex(pd.date_range(hist.index.min(), end, freq="h", inclusive="left"))

    def live(df: pd.DataFrame, col: str) -> pd.Series:
        return df.set_index("hour_start_utc")[col].reindex(target)

    market.loc[target, "pool_price"] = float("nan")
    market.loc[target, "load_forecast"] = live(load, "load_forecast").to_numpy()
    market.loc[target, "wind_forecast"] = live(wind, "forecast_opt").to_numpy()
    market.loc[target, "wind_forecast_min"] = live(wind, "forecast_min").to_numpy()
    market.loc[target, "wind_forecast_max"] = live(wind, "forecast_max").to_numpy()
    market.loc[target, "wind_capacity_mw"] = live(wind, "capacity_mw").to_numpy()
    market.loc[target, "solar_forecast"] = live(solar, "forecast_opt").to_numpy()
    return market


def _model_version() -> str:
    sha = os.getenv("GITHUB_SHA")
    if sha:
        return sha[:12]
    try:
        return subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run(now: pd.Timestamp | None = None, root: Path | None = None) -> Path | None:
    now = now or pd.Timestamp.now(tz="UTC")
    root = root or live_dir()
    issue = due_issue_time(now, issued_times(root))
    if issue is None:
        print(f"{now:%Y-%m-%d %H:%M} UTC: no forecast due (already issued or before {SETTLE_MARGIN} past midnight)")
        return None

    frames = snapshot(now, root)
    hist = load_market()
    hist = hist[hist.index < issue]
    train = build_features(hist).dropna(subset=["pool_price"])
    models = fit(train)

    features = build_features(build_live_market(hist, frames["load"], frames["wind"], frames["solar"], issue))
    target = features[features["issue_time"] == issue]
    forecast = predict(models, target)
    forecast["issue_time"] = issue
    forecast["horizon_h"] = target["horizon_h"]
    forecast["hour_local"] = target["hour_local"]
    forecast["same_hour_yesterday"] = baselines.same_hour_yesterday(target)
    forecast["same_hour_last_week"] = baselines.same_hour_last_week(target)
    forecast["spike_rate_trailing_90d"] = baselines.trailing_spike_rate(
        (train["pool_price"] > SPIKE_THRESHOLD).astype(int), target["issue_time"])
    forecast["created_at"] = now
    forecast["minutes_after_issue"] = int((now - issue) / pd.Timedelta(minutes=1))
    forecast["inputs_complete"] = bool(target[KEY_INPUTS].notna().all().all())
    forecast["last_training_hour"] = train.index.max()
    forecast["model_version"] = _model_version()

    path = store_forecast(forecast, issue, root)
    missing = [c for c in KEY_INPUTS if target[c].isna().any()]
    print(f"issued {issue.tz_convert(TZ):%Y-%m-%d} ({len(forecast)} hours) -> {path}"
          + (f"; WARNING missing inputs: {missing}" if missing else ""))
    return path


if __name__ == "__main__":
    run()
