# Model card

## Task
Day-ahead hourly Alberta pool price. A forecast is issued at local midnight
(America/Edmonton) for every hour of that day: 23, 24 or 25 hours depending on
daylight saving. Outputs per hour: P10, P50, P90 and P(price > $200/MWh).

## Model
scikit-learn `HistGradientBoostingRegressor(loss="quantile")`, one per quantile,
plus an isotonic-calibrated `HistGradientBoostingClassifier` for spikes. The spike
classifier weights training hours by age (weight halves every 180 days), adopted
after a pre-registered experiment: [experiments/spike_recency.md](experiments/spike_recency.md).
Quantiles are sorted to prevent crossing and clipped to the $0 to $999.99 market bounds.

Calibration: the last 90 days of each training set are held out from a first fit.
On them, (1) conformalized quantile regression sets how much to widen or narrow
the P10 to P90 band for 80% coverage, and (2) the P(spike) alert threshold is set
to maximize F1. The models are then refit on all the training data and keep both
settings.

## Features (all known at issue time)
- Calendar: local hour, day of week, month, weekend, DST, forecast horizon.
- AESO load forecast; AESO wind forecast (most likely, min to max spread, capacity);
  AESO solar forecast; net load forecast (load minus wind minus solar).
- Price history settled before issue time: same hour 24h and 168h earlier, last
  price, 24h mean and max, 168h mean, share of $0 hours in the past week.

Not used: actual load, wind or solar; AESO's price forecast (short-horizon);
merit order (~60-day publication lag); AECO gas (no free daily source yet).

## Data
AESO API (pool price, load) and AESO yearly wind and solar files, January 2022
to December 2026. Wind and solar start in 2022, so that is the training start.

## Evaluation
Walk-forward backtest: each month from January 2023 is forecast by a model
trained only on earlier months (expanding window). Reported by year.
Metrics: MAE, average pinball loss over P10/P50/P90, P10 to P90 coverage, spike
precision and recall at the alert threshold, and spike Brier score. No MAPE: up to 11% of hours settle at $0.

| Year | Mean price | Model MAE | Same hour yesterday | Same hour last week | P10 to P90 coverage |
|---|---|---|---|---|---|
| 2023 | $133.6 | 81.3 | 112.7 | 134.1 | 82% |
| 2024 | $62.8 | 41.6 | 53.8 | 68.1 | 83% |
| 2025 | $43.7 | 28.2 | 45.6 | 49.5 | 82% |
| 2026 (to Dec 21) | $33.5 | 20.9 | 34.5 | 39.0 | 82% |

Spike alerts (price > $200/MWh). The baseline alerts when yesterday's same hour was a spike.

| Year | Spike hours | Model precision | Model recall | Baseline precision / recall | Model Brier | Constant-rate Brier* |
|---|---|---|---|---|---|---|
| 2023 | 1,541 | 34% | 75% | 40% / 40% | 0.131 | 0.145 |
| 2024 | 503 | 36% | 47% | 35% / 35% | 0.045 | 0.054 |
| 2025 | 255 | 15% | 24% | 18% / 18% | 0.027 | 0.028 |
| 2026 | 171 | 6% | 31% | 14% / 14% | 0.025 | 0.020 |

\*Brier score of predicting that year's actual spike rate every hour (uses hindsight; a reference, not a baseline).

Full table: `artifacts/backtest_metrics.csv` (regenerate with `python -m models.backtest`).

## Scorecard
Every backtest ends with a pass/fail scorecard (`models/scorecard.py`, saved to
`artifacts/scorecard.csv`; rerun alone with `python -m models.scorecard`). Checks run
by year and by season; range coverage also by local hour. Minimum bars:

| Check | Target |
|---|---|
| P50 MAE skill vs best naive baseline (all hours, and spike hours) | > 0 |
| P10 to P90 coverage | 77% to 83% |
| Share of hours below P10, and above P90 | 7% to 13% each |
| Spike Brier skill vs trailing 90-day spike rate (known at issue time) | > 0 |
| Mean P(spike) / actual spike rate | 0.75 to 1.25 |
| Spike average precision / spike rate | >= 3 |
| Spike alert F1 minus "spike same hour yesterday" F1 | > 0 |

Current verdict: **26 fails**. Passing: P50 skill in every year and season, range
coverage in every year and season, upper edge everywhere. Failing:
- Spike-hour P50 skill in 2025 (-2%) and 2026 (-1%): worse than baselines on the hours that matter most.
- Coverage by hour: too wide overnight (~85%, midnight to 5 a.m.), too narrow at 7 p.m. (76.6%).
  The conformal widening is one dollar amount for every hour. A per-hour adjustment was
  tested and rejected ([experiments/band_by_hour.md](experiments/band_by_hour.md)): it fixed
  the evening peak but over-covered almost everywhere (14 of 24 hours above 83%, band 7% wider),
  because ~90 calibration rows per hour make each adjustment noisy and conservative.
- Lower edge too low in 2023 and spring (6.3 to 6.7% below P10).
- Spike probabilities: too high on average in most years and in winter (2.5x), Brier
  worse than the trailing rate in 2026 and in winter, alert F1 below persistence in 2026.
  Three steadier alert thresholds (fixed 0.5, matched to the spike rate, F1 on 180 days)
  were tested and rejected ([experiments/spike_threshold.md](experiments/spike_threshold.md)):
  none beat persistence in 2026, so the 2026 alert problem lies in the probabilities, not
  the threshold.

## Live forecasts
Issued daily at local midnight by `models/predict.py`, retrained each day on all
settled hours before the issue time, with inputs from a fresh snapshot of AESO's
7-day wind and solar reports and load forecast. Stored once, never overwritten, with
the creation time, minutes after issue, whether every key input was present, and
the code version. Scored by `models/track.py` on settled, on-time (within 180
minutes), complete forecasts; the scorecard starts after 30 such days.

Train/serve difference: training uses AESO's yearly wind and solar files (horizon
unknown); live uses the 7-day report as it stood at midnight. Live accuracy will
show whether that costs anything.

## Limitations
- **Spike alerts are weak now that spikes are rare.** Spikes fell from 18% of hours
  (2023) to 2% (2026). Recency weighting cut the 2026 average P(spike) from 7% to 3%
  (actual 2%) and improved Brier every year, but the 2026 Brier is still worse than a
  constant rate. On alert F1 the model ties the same-hour-yesterday baseline in 2025
  (0.187 vs 0.184) and loses in 2026.
  Weighting also lowered 2025 recall (40% to 24%).
- **A 365-day training window was better on error and calibration** in the same
  experiment (2026 Brier 0.018) but failed the pre-set rule on ranking rare spikes
  (2025 average precision down 15%), so it was not adopted. Worth retesting once
  more rare-regime data exists.
- **Generator outages are not inputs (tested, not adopted).** Outages as of midnight
  (thermal outage MW, available dispatchable MW, and a supply cushion per hour) lowered
  MAE in 2023 to 2025 (by 5%, 11% and 5%) and overall pinball loss by 7%, but raised
  2026 MAE by 11% ($20.9 to $23.3) and added 2 scorecard FAILs, so they failed the pre-set
  rule ([experiments/outages.md](experiments/outages.md)). The data is ingested and the
  forward outage plan is snapshotted hourly for a later test.
- **Unknown wind and solar forecast horizon.** AESO's yearly files hold one forecast
  per hour without an issue time. If it was made less than 24 hours ahead, the
  backtest is somewhat optimistic. The same applies to AESO's load forecast.
- **No fuel price.** AECO gas is not an input yet; price lags carry the gas level.
- **Single pool price.** See market_notes.md on locational pricing.
