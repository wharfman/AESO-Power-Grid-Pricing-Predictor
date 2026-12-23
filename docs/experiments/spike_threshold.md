# Experiment: spike alert threshold

Experiment: a more stable spike alert threshold.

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

## Decision

- **B fixed_0.5**: fails: 1: 2025 F1 not higher; 1: 2026 F1 not higher; 2: 3 persistence FAILs, not fewer than 2; 3: year 2023 F1 more than 5% lower; 3: year 2024 F1 more than 5% lower; 3: season spring F1 more than 5% lower
- **C rate_matched**: fails: 1: 2026 F1 not higher; 2: 2 persistence FAILs, not fewer than 2; 3: season spring F1 more than 5% lower
- **D f1_180**: fails: 1: 2025 F1 not higher; 1: 2026 F1 not higher; 2: 3 persistence FAILs, not fewer than 2; 3: year 2023 F1 more than 5% lower; 3: season fall F1 more than 5% lower; 3: season winter F1 more than 5% lower

**Adopted: A current**

## Overall

| group   | variant        |   spike_rate |   alert_rate |   mean_threshold |   precision |   recall |     f1 |   persistence_f1 |
|:--------|:---------------|-------------:|-------------:|-----------------:|------------:|---------:|-------:|-----------------:|
| all     | A current      |       0.0709 |       0.1518 |           0.2243 |      0.2856 |   0.6113 | 0.3893 |           0.3480 |
| all     | B fixed_0.5    |       0.0709 |       0.0361 |           0.5000 |      0.5377 |   0.2741 | 0.3631 |           0.3480 |
| all     | C rate_matched |       0.0709 |       0.1217 |           0.2355 |      0.3134 |   0.5381 | 0.3961 |           0.3480 |
| all     | D f1_180       |       0.0709 |       0.1810 |           0.2318 |      0.2569 |   0.6559 | 0.3692 |           0.3480 |

## By year

|   group | variant        |   spike_rate |   alert_rate |   mean_threshold |   precision |   recall |     f1 |   persistence_f1 |
|--------:|:---------------|-------------:|-------------:|-----------------:|------------:|---------:|-------:|-----------------:|
|    2023 | A current      |       0.1759 |       0.3861 |           0.3736 |      0.3433 |   0.7534 | 0.4717 |           0.3987 |
|    2023 | B fixed_0.5    |       0.1759 |       0.1151 |           0.5000 |      0.5298 |   0.3465 | 0.4190 |           0.3987 |
|    2023 | C rate_matched |       0.1759 |       0.3118 |           0.4153 |      0.3772 |   0.6684 | 0.4822 |           0.3987 |
|    2023 | D f1_180       |       0.1759 |       0.5795 |           0.2614 |      0.2725 |   0.8975 | 0.4180 |           0.3987 |
|    2024 | A current      |       0.0573 |       0.0733 |           0.3451 |      0.3634 |   0.4652 | 0.4080 |           0.3459 |
|    2024 | B fixed_0.5    |       0.0573 |       0.0286 |           0.5000 |      0.5697 |   0.2843 | 0.3793 |           0.3459 |
|    2024 | C rate_matched |       0.0573 |       0.0652 |           0.3424 |      0.3909 |   0.4453 | 0.4164 |           0.3459 |
|    2024 | D f1_180       |       0.0573 |       0.0372 |           0.4471 |      0.4954 |   0.3221 | 0.3904 |           0.3459 |
|    2025 | A current      |       0.0291 |       0.0467 |           0.1202 |      0.1516 |   0.2431 | 0.1867 |           0.1843 |
|    2025 | B fixed_0.5    |       0.0291 |       0.0000 |           0.5000 |    nan      |   0.0000 | 0.0000 |           0.1843 |
|    2025 | C rate_matched |       0.0291 |       0.0217 |           0.1195 |      0.2474 |   0.1843 | 0.2112 |           0.1843 |
|    2025 | D f1_180       |       0.0291 |       0.0216 |           0.1451 |      0.2011 |   0.1490 | 0.1712 |           0.1843 |
|    2026 | A current      |       0.0200 |       0.0998 |           0.0535 |      0.0622 |   0.3099 | 0.1036 |           0.1404 |
|    2026 | B fixed_0.5    |       0.0200 |       0.0000 |           0.5000 |    nan      |   0.0000 | 0.0000 |           0.1404 |
|    2026 | C rate_matched |       0.0200 |       0.0874 |           0.0599 |      0.0375 |   0.1637 | 0.0611 |           0.1404 |
|    2026 | D f1_180       |       0.0200 |       0.0835 |           0.0688 |      0.0519 |   0.2164 | 0.0837 |           0.1404 |

## By season (2023 to 2026)

| group   | variant        |   spike_rate |   alert_rate |   mean_threshold |   precision |   recall |     f1 |   persistence_f1 |
|:--------|:---------------|-------------:|-------------:|-----------------:|------------:|---------:|-------:|-----------------:|
| fall    | A current      |       0.0649 |       0.1175 |           0.2143 |      0.2658 |   0.4815 | 0.3425 |           0.2155 |
| fall    | B fixed_0.5    |       0.0649 |       0.0459 |           0.5000 |      0.4140 |   0.2928 | 0.3430 |           0.2155 |
| fall    | C rate_matched |       0.0649 |       0.0769 |           0.2225 |      0.3244 |   0.3845 | 0.3519 |           0.2155 |
| fall    | D f1_180       |       0.0649 |       0.1465 |           0.1926 |      0.2313 |   0.5220 | 0.3205 |           0.2155 |
| spring  | A current      |       0.0734 |       0.0992 |           0.2705 |      0.3756 |   0.5077 | 0.4318 |           0.3867 |
| spring  | B fixed_0.5    |       0.0734 |       0.0076 |           0.5000 |      0.7313 |   0.0756 | 0.1371 |           0.3867 |
| spring  | C rate_matched |       0.0734 |       0.0927 |           0.2732 |      0.3264 |   0.4120 | 0.3643 |           0.3867 |
| spring  | D f1_180       |       0.0734 |       0.1544 |           0.2551 |      0.3331 |   0.7006 | 0.4515 |           0.3867 |
| summer  | A current      |       0.0865 |       0.2050 |           0.1654 |      0.3214 |   0.7618 | 0.4520 |           0.4246 |
| summer  | B fixed_0.5    |       0.0865 |       0.0499 |           0.5000 |      0.6440 |   0.3717 | 0.4714 |           0.4246 |
| summer  | C rate_matched |       0.0865 |       0.1624 |           0.1801 |      0.3794 |   0.7120 | 0.4950 |           0.4246 |
| summer  | D f1_180       |       0.0865 |       0.1701 |           0.2431 |      0.3322 |   0.6531 | 0.4404 |           0.4246 |
| winter  | A current      |       0.0582 |       0.1864 |           0.2479 |      0.2072 |   0.6640 | 0.3159 |           0.3290 |
| winter  | B fixed_0.5    |       0.0582 |       0.0415 |           0.5000 |      0.5086 |   0.3625 | 0.4233 |           0.3290 |
| winter  | C rate_matched |       0.0582 |       0.1559 |           0.2674 |      0.2280 |   0.6110 | 0.3320 |           0.3290 |
| winter  | D f1_180       |       0.0582 |       0.2560 |           0.2362 |      0.1718 |   0.7556 | 0.2799 |           0.3290 |
