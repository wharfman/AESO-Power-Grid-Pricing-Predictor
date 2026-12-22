# Experiment: spike classifier recency

Experiment: does recency (window or half-life weights) improve the spike classifier?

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

## Decision

- **B window_365**: fails: 4: 2025 average precision more than 5% lower
- **C halflife_180**: passes all rules

**Adopted: C halflife_180**

## Overall

| group   | variant        |   spike_rate |   mean_p |   brier |    ece |   avg_precision |   precision |   recall |
|:--------|:---------------|-------------:|---------:|--------:|-------:|----------------:|------------:|---------:|
| all     | A current      |       0.0709 |   0.1377 |  0.0594 | 0.0679 |          0.4284 |      0.2951 |   0.6162 |
| all     | B window_365   |       0.0709 |   0.0894 |  0.0529 | 0.0203 |          0.3933 |      0.3102 |   0.5377 |
| all     | C halflife_180 |       0.0709 |   0.1097 |  0.0571 | 0.0395 |          0.4217 |      0.2869 |   0.6113 |

## By year

|   group | variant        |   spike_rate |   mean_p |   brier |    ece |   avg_precision |   precision |   recall |
|--------:|:---------------|-------------:|---------:|--------:|-------:|----------------:|------------:|---------:|
|    2023 | A current      |       0.1759 |   0.3059 |  0.1346 | 0.1338 |          0.5054 |      0.3663 |   0.7664 |
|    2023 | B window_365   |       0.1759 |   0.2074 |  0.1190 | 0.0385 |          0.4688 |      0.3789 |   0.6262 |
|    2023 | C halflife_180 |       0.1759 |   0.2956 |  0.1311 | 0.1218 |          0.5036 |      0.3433 |   0.7534 |
|    2024 | A current      |       0.0573 |   0.1057 |  0.0458 | 0.0495 |          0.4220 |      0.3191 |   0.4314 |
|    2024 | B window_365   |       0.0573 |   0.0987 |  0.0457 | 0.0433 |          0.3747 |      0.3082 |   0.3976 |
|    2024 | C halflife_180 |       0.0573 |   0.0868 |  0.0453 | 0.0305 |          0.4039 |      0.3634 |   0.4652 |
|    2025 | A current      |       0.0291 |   0.0671 |  0.0287 | 0.0390 |          0.1485 |      0.1661 |   0.4000 |
|    2025 | B window_365   |       0.0291 |   0.0282 |  0.0274 | 0.0057 |          0.1265 |      0.1452 |   0.3451 |
|    2025 | C halflife_180 |       0.0291 |   0.0239 |  0.0265 | 0.0052 |          0.1913 |      0.1516 |   0.2431 |
|    2026 | A current      |       0.0201 |   0.0702 |  0.0276 | 0.0502 |          0.0379 |      0.0344 |   0.1287 |
|    2026 | B window_365   |       0.0201 |   0.0213 |  0.0183 | 0.0034 |          0.1590 |      0.1566 |   0.4386 |
|    2026 | C halflife_180 |       0.0201 |   0.0303 |  0.0247 | 0.0247 |          0.0469 |      0.0639 |   0.3099 |

## By season (2023 to 2026)

| group   | variant        |   spike_rate |   mean_p |   brier |    ece |   avg_precision |   precision |   recall |
|:--------|:---------------|-------------:|---------:|--------:|-------:|----------------:|------------:|---------:|
| fall    | A current      |       0.0649 |   0.1228 |  0.0614 | 0.0587 |          0.3185 |      0.3003 |   0.4550 |
| fall    | B window_365   |       0.0649 |   0.0766 |  0.0512 | 0.0130 |          0.3348 |      0.2845 |   0.5450 |
| fall    | C halflife_180 |       0.0649 |   0.0967 |  0.0608 | 0.0498 |          0.3089 |      0.2658 |   0.4815 |
| spring  | A current      |       0.0734 |   0.1183 |  0.0538 | 0.0520 |          0.4889 |      0.3840 |   0.5417 |
| spring  | B window_365   |       0.0734 |   0.0893 |  0.0514 | 0.0272 |          0.4844 |      0.3229 |   0.5910 |
| spring  | C halflife_180 |       0.0734 |   0.0889 |  0.0512 | 0.0303 |          0.5180 |      0.3756 |   0.5077 |
| summer  | A current      |       0.0865 |   0.1423 |  0.0614 | 0.0663 |          0.5600 |      0.3208 |   0.7945 |
| summer  | B window_365   |       0.0865 |   0.0833 |  0.0597 | 0.0307 |          0.5221 |      0.3278 |   0.4948 |
| summer  | C halflife_180 |       0.0865 |   0.1089 |  0.0586 | 0.0291 |          0.5359 |      0.3214 |   0.7618 |
| winter  | A current      |       0.0583 |   0.1687 |  0.0609 | 0.1105 |          0.4155 |      0.2051 |   0.6232 |
| winter  | B window_365   |       0.0583 |   0.1091 |  0.0489 | 0.0512 |          0.3734 |      0.3014 |   0.5255 |
| winter  | C halflife_180 |       0.0583 |   0.1458 |  0.0580 | 0.0883 |          0.4532 |      0.2103 |   0.6640 |

## By season, rare-spike regime (2025 to 2026)

| group   | variant        |   spike_rate |   mean_p |   brier |    ece |   avg_precision |   precision |   recall |
|:--------|:---------------|-------------:|---------:|--------:|-------:|----------------:|------------:|---------:|
| fall    | A current      |       0.0359 |   0.0559 |  0.0320 | 0.0252 |          0.2696 |      0.2475 |   0.3185 |
| fall    | B window_365   |       0.0359 |   0.0276 |  0.0326 | 0.0104 |          0.1678 |      0.1806 |   0.4395 |
| fall    | C halflife_180 |       0.0359 |   0.0169 |  0.0327 | 0.0191 |          0.2450 |      0.1659 |   0.2420 |
| spring  | A current      |       0.0188 |   0.0535 |  0.0201 | 0.0347 |          0.0644 |      0.1489 |   0.0843 |
| spring  | B window_365   |       0.0188 |   0.0192 |  0.0173 | 0.0034 |          0.1601 |      0.1387 |   0.3976 |
| spring  | C halflife_180 |       0.0188 |   0.0144 |  0.0181 | 0.0044 |          0.0811 |      0.3333 |   0.1446 |
| summer  | A current      |       0.0281 |   0.0606 |  0.0272 | 0.0325 |          0.1148 |      0.1359 |   0.4032 |
| summer  | B window_365   |       0.0281 |   0.0254 |  0.0255 | 0.0036 |          0.1707 |      0.1437 |   0.4113 |
| summer  | C halflife_180 |       0.0281 |   0.0199 |  0.0258 | 0.0082 |          0.1597 |      0.1205 |   0.4274 |
| winter  | A current      |       0.0152 |   0.1074 |  0.0339 | 0.0924 |          0.0394 |      0.0267 |   0.2742 |
| winter  | B window_365   |       0.0152 |   0.0273 |  0.0159 | 0.0122 |          0.0968 |      0.0909 |   0.1613 |
| winter  | C halflife_180 |       0.0152 |   0.0594 |  0.0259 | 0.0469 |          0.0311 |      0.0225 |   0.1935 |
