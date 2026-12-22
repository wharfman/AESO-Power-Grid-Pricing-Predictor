# Experiment: per-hour band adjustment

> The experiment failed its rule and its code was removed. To rerun it, check out commit `56e440b` and run `python -m models.experiment_band_by_hour`.

Experiment: per-hour conformal band adjustment.

Hypothesis: one band adjustment for all hours over-covers quiet overnight hours
(~85%) and under-covers the evening peak (76.6% at 7 p.m.). Calibrating each local
hour of day separately on the same 90-day window should even out coverage by hour.

Variants (same quantile model fits each month; only the adjustment differs):
  A global:   one adjustment for every hour (current)
  B per_hour: one adjustment per local hour, ~90 calibration rows each

Pre-registered adoption rule (B vs A), all out of sample:
  1. Fixes the problem: fewer local hours outside 77-83% coverage, and a smaller
     worst-hour |coverage - 80%|.
  2. No new failures: coverage, share below P10 and share above P90 add no FAIL
     by year or by season (scorecard bars).
  3. Not just wider: mean band width (P90 - P10) overall at most 5% wider.
  4. Quantile accuracy: mean P10/P90 pinball loss not worse overall, and at most
     2% worse in any year.
Adopt B only if all pass.

## Decision

- **B per_hour**: fails: 1: hours outside 77-83% not fewer (14 vs 9); 2: new P10-P90 coverage FAIL by year: 2023, 2024, 2025; 2: new Share below P10 FAIL by year: 2025; 2: new P10-P90 coverage FAIL by season: fall, spring, winter; 3: mean width +6.8%

**Adopted: A global**

## Overall

| group   | variant    |   P10-P90 coverage |   Share below P10 |   Share above P90 |   mean width |   pinball P10/P90 |
|:--------|:-----------|-------------------:|------------------:|------------------:|-------------:|------------------:|
| all     | A global   |              0.819 |             0.086 |             0.095 |      124.816 |            11.749 |
| all     | B per_hour |              0.834 |             0.077 |             0.089 |      133.281 |            11.709 |

## By year

|   group | variant    |   P10-P90 coverage |   Share below P10 |   Share above P90 |   mean width |   pinball P10/P90 |
|--------:|:-----------|-------------------:|------------------:|------------------:|-------------:|------------------:|
|    2023 | A global   |              0.819 |             0.067 |             0.114 |      211.585 |            20.192 |
|    2024 | A global   |              0.826 |             0.098 |             0.076 |      132.338 |            11.105 |
|    2025 | A global   |              0.815 |             0.074 |             0.111 |       77.805 |             8.813 |
|    2026 | A global   |              0.816 |             0.104 |             0.080 |       76.133 |             6.746 |
|    2023 | B per_hour |              0.838 |             0.060 |             0.102 |      239.187 |            19.956 |
|    2024 | B per_hour |              0.838 |             0.088 |             0.074 |      134.699 |            11.133 |
|    2025 | B per_hour |              0.830 |             0.064 |             0.106 |       80.360 |             8.848 |
|    2026 | B per_hour |              0.828 |             0.096 |             0.076 |       77.284 |             6.761 |

## By season

| group   | variant    |   P10-P90 coverage |   Share below P10 |   Share above P90 |   mean width |   pinball P10/P90 |
|:--------|:-----------|-------------------:|------------------:|------------------:|-------------:|------------------:|
| fall    | A global   |              0.823 |             0.083 |             0.095 |      124.633 |            11.462 |
| spring  | A global   |              0.818 |             0.063 |             0.119 |      104.641 |            12.108 |
| summer  | A global   |              0.810 |             0.110 |             0.081 |      142.683 |            12.740 |
| winter  | A global   |              0.825 |             0.088 |             0.087 |      127.419 |            10.632 |
| fall    | B per_hour |              0.836 |             0.072 |             0.092 |      130.951 |            11.595 |
| spring  | B per_hour |              0.831 |             0.055 |             0.114 |      112.677 |            11.985 |
| summer  | B per_hour |              0.829 |             0.101 |             0.071 |      157.130 |            12.528 |
| winter  | B per_hour |              0.839 |             0.081 |             0.080 |      132.286 |            10.678 |

## By local hour

|   group | variant    |   P10-P90 coverage |   Share below P10 |   Share above P90 |   mean width |   pinball P10/P90 |
|--------:|:-----------|-------------------:|------------------:|------------------:|-------------:|------------------:|
|       0 | A global   |              0.848 |             0.058 |             0.094 |       76.456 |             6.456 |
|       1 | A global   |              0.851 |             0.074 |             0.075 |       70.151 |             5.158 |
|       2 | A global   |              0.847 |             0.079 |             0.074 |       67.364 |             4.628 |
|       3 | A global   |              0.859 |             0.080 |             0.061 |       67.048 |             4.552 |
|       4 | A global   |              0.851 |             0.076 |             0.073 |       69.447 |             5.009 |
|       5 | A global   |              0.835 |             0.085 |             0.080 |       81.406 |             6.732 |
|       6 | A global   |              0.821 |             0.071 |             0.108 |      104.712 |             9.647 |
|       7 | A global   |              0.819 |             0.077 |             0.103 |      117.328 |            11.063 |
|       8 | A global   |              0.841 |             0.061 |             0.098 |      116.941 |            10.934 |
|       9 | A global   |              0.831 |             0.081 |             0.088 |      109.733 |             9.677 |
|      10 | A global   |              0.815 |             0.097 |             0.088 |      109.260 |             9.219 |
|      11 | A global   |              0.828 |             0.095 |             0.077 |      111.545 |             9.579 |
|      12 | A global   |              0.810 |             0.110 |             0.079 |      113.618 |             9.691 |
|      13 | A global   |              0.812 |             0.104 |             0.084 |      118.926 |            11.351 |
|      14 | A global   |              0.800 |             0.103 |             0.096 |      120.370 |            10.928 |
|      15 | A global   |              0.816 |             0.096 |             0.088 |      133.898 |            12.136 |
|      16 | A global   |              0.810 |             0.094 |             0.095 |      174.644 |            16.083 |
|      17 | A global   |              0.789 |             0.084 |             0.127 |      201.574 |            21.209 |
|      18 | A global   |              0.794 |             0.088 |             0.119 |      205.690 |            21.835 |
|      19 | A global   |              0.766 |             0.093 |             0.141 |      213.525 |            24.328 |
|      20 | A global   |              0.776 |             0.086 |             0.139 |      203.578 |            23.431 |
|      21 | A global   |              0.789 |             0.092 |             0.119 |      166.427 |            17.674 |
|      22 | A global   |              0.821 |             0.091 |             0.088 |      127.932 |            11.955 |
|      23 | A global   |              0.822 |             0.084 |             0.094 |      114.257 |             8.736 |
|       0 | B per_hour |              0.822 |             0.076 |             0.103 |       74.996 |             6.360 |
|       1 | B per_hour |              0.826 |             0.084 |             0.090 |       66.362 |             5.108 |
|       2 | B per_hour |              0.821 |             0.098 |             0.081 |       63.799 |             4.580 |
|       3 | B per_hour |              0.839 |             0.096 |             0.065 |       64.424 |             4.504 |
|       4 | B per_hour |              0.837 |             0.090 |             0.074 |       66.881 |             4.958 |
|       5 | B per_hour |              0.832 |             0.090 |             0.079 |       80.839 |             6.716 |
|       6 | B per_hour |              0.814 |             0.083 |             0.103 |      112.478 |             9.524 |
|       7 | B per_hour |              0.823 |             0.078 |             0.099 |      122.565 |            11.053 |
|       8 | B per_hour |              0.839 |             0.069 |             0.092 |      120.186 |            10.957 |
|       9 | B per_hour |              0.835 |             0.079 |             0.086 |      109.487 |             9.671 |
|      10 | B per_hour |              0.837 |             0.082 |             0.081 |      111.483 |             9.262 |
|      11 | B per_hour |              0.856 |             0.072 |             0.072 |      113.160 |             9.597 |
|      12 | B per_hour |              0.841 |             0.085 |             0.074 |      116.304 |             9.760 |
|      13 | B per_hour |              0.847 |             0.079 |             0.074 |      128.156 |            11.411 |
|      14 | B per_hour |              0.828 |             0.083 |             0.090 |      132.511 |            10.963 |
|      15 | B per_hour |              0.850 |             0.074 |             0.076 |      149.448 |            12.276 |
|      16 | B per_hour |              0.837 |             0.077 |             0.087 |      192.068 |            16.174 |
|      17 | B per_hour |              0.841 |             0.057 |             0.103 |      235.641 |            20.806 |
|      18 | B per_hour |              0.843 |             0.057 |             0.100 |      233.987 |            21.827 |
|      19 | B per_hour |              0.833 |             0.054 |             0.112 |      246.235 |            24.067 |
|      20 | B per_hour |              0.825 |             0.059 |             0.116 |      233.014 |            23.131 |
|      21 | B per_hour |              0.828 |             0.061 |             0.112 |      183.098 |            17.631 |
|      22 | B per_hour |              0.828 |             0.084 |             0.088 |      128.711 |            12.008 |
|      23 | B per_hour |              0.830 |             0.081 |             0.089 |      113.211 |             8.707 |
