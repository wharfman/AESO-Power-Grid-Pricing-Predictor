# Experiment: generator outages as features

> The experiment failed its rule and its code was removed. To rerun it, check out commit `97e009f` and run `python -m models.experiment_outages`.

Experiment: do generator outages known at issue time improve the forecast?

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

## Decision

- **B outages**: fails: 4: 2026 mae more than 5% worse; 5: scorecard FAILs 26 -> 28
- Scorecard FAILs: A current 26, B outages 28

**Adopted: A current**

## Summary (overall and by year)

| variant   | group   |     mae |   pinball_avg |   brier |   avg_precision |
|:----------|:--------|--------:|--------------:|--------:|----------------:|
| A current | 2023    | 81.3241 |       27.0154 |  0.1311 |          0.5036 |
| A current | 2024    | 41.5882 |       14.3348 |  0.0453 |          0.4039 |
| A current | 2025    | 28.2340 |       10.5813 |  0.0265 |          0.1913 |
| A current | 2026    | 20.9440 |        7.9964 |  0.0249 |          0.0461 |
| A current | all     | 43.1648 |       15.0269 |  0.0572 |          0.4215 |
| B outages | 2023    | 77.2131 |       25.6775 |  0.1310 |          0.5439 |
| B outages | 2024    | 37.0069 |       12.5941 |  0.0439 |          0.4417 |
| B outages | 2025    | 26.8771 |        9.5374 |  0.0265 |          0.1573 |
| B outages | 2026    | 23.3475 |        8.0471 |  0.0250 |          0.0577 |
| B outages | all     | 41.2235 |       14.0015 |  0.0568 |          0.4577 |

## Backtest metrics by year

### A current

|      year |     hours |     mae |   pinball_avg |   p10_p90_coverage |   spike_hours |   spike_precision |   spike_recall |   spike_brier |
|----------:|----------:|--------:|--------------:|-------------------:|--------------:|------------------:|---------------:|--------------:|
| 2023.0000 | 8760.0000 | 81.3241 |       27.0154 |             0.8188 |     1541.0000 |            0.3433 |         0.7534 |        0.1311 |
| 2024.0000 | 8784.0000 | 41.5882 |       14.3348 |             0.8258 |      503.0000 |            0.3634 |         0.4652 |        0.0453 |
| 2025.0000 | 8760.0000 | 28.2340 |       10.5813 |             0.8150 |      255.0000 |            0.1516 |         0.2431 |        0.0265 |
| 2026.0000 | 8534.0000 | 20.9440 |        7.9964 |             0.8157 |      171.0000 |            0.0622 |         0.3099 |        0.0249 |

### B outages

|      year |     hours |     mae |   pinball_avg |   p10_p90_coverage |   spike_hours |   spike_precision |   spike_recall |   spike_brier |
|----------:|----------:|--------:|--------------:|-------------------:|--------------:|------------------:|---------------:|--------------:|
| 2023.0000 | 8760.0000 | 77.2131 |       25.6775 |             0.8250 |     1541.0000 |            0.4022 |         0.7508 |        0.1310 |
| 2024.0000 | 8784.0000 | 37.0069 |       12.5941 |             0.8440 |      503.0000 |            0.4381 |         0.3658 |        0.0439 |
| 2025.0000 | 8760.0000 | 26.8771 |        9.5374 |             0.8153 |      255.0000 |            0.1688 |         0.4196 |        0.0265 |
| 2026.0000 | 8534.0000 | 23.3475 |        8.0471 |             0.8215 |      171.0000 |            0.0717 |         0.4678 |        0.0250 |
