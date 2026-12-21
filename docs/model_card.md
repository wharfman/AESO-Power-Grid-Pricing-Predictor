# Model card

- **Task:** 24-hour-ahead hourly Alberta pool price; P10/P50/P90 and P(price > $200/MWh).
- **Model:** scikit-learn HistGradientBoosting (quantile regressors + calibrated classifier).
- **Training data:** TBD
- **Evaluation:** rolling-window backtest, reported by year. MAE, pinball loss,
  interval coverage, spike precision and recall. No MAPE (zero-price hours).
- **Baselines:** same hour yesterday, same hour last week; AESO forecast at 2h only.
- **Results:** TBD
- **Limitations:** TBD (see market_notes.md on locational pricing).
