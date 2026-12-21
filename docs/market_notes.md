# Alberta market notes

## Context
- Gas supplied about 77% of Alberta's 2025 generation, so AECO gas sets the
  marginal cost in most hours.
- Many oil sands sites run cogeneration and both buy and sell power.
- Price floor $0/MWh, cap $999.99/MWh. The share of $0 hours rose from 0.5% (2023)
  to 8% (2025) and 11% (2026 to date).
- Average price fell from $134/MWh (2023) to $63 (2024), $44 (2025) and $34 (2026 to date).

## Data source decisions
- **Pool price and load:** AESO API gateway (`apimgw.aeso.ca`, `API-KEY` header).
  History back to 2001, so the bulk CSV backfill is not needed.
- **Wind and solar:** AESO yearly forecast vs actual files (2022 onward), linked
  from the AESO wind and solar forecasting page. No forecast issue time in the files.
- **Weather:** not used yet. Open-Meteo day-ahead forecasts exist for temperature
  from 2021, but for wind only from 2024.
- **AECO daily gas price:** deferred to phase 3 (cogeneration page). Source and
  terms still to be confirmed.

## Restructured Energy Market: locational pricing
The single pool price is expected to be replaced by locational prices (MSA
expects 2028; earlier sources said mid-2027). What this would break:
- **The target.** The model predicts one province-wide price. Each site would pay
  or earn the price at its own location, which this model cannot produce.
- **The features.** Province-wide load and wind do not capture transmission
  congestion, which drives price differences between locations.
- **The history.** Years of single-price data would no longer describe the price a
  site actually faces; a model would need location-specific history, which starts
  only when the new market does.
- **The decision layer.** Spark spread and dispatch savings must use the site's own
  locational price, not the pool price.
