# Data dictionary

`fct_hourly_market` (dbt mart): one row per settled hour. "Known at" is when the
value becomes available; it decides whether the value can be a model input.

| Column | Units | Source | Known at | Model input? |
|---|---|---|---|---|
| hour_start_utc | UTC, hour beginning | AESO | n/a | key |
| pool_price | CAD/MWh | AESO API pool price | end of hour | target; lags only |
| aeso_price_forecast | CAD/MWh | AESO API pool price | short horizon (about 2h) | no |
| load_actual | MW | AESO API actual forecast | end of hour | no |
| load_forecast | MW | AESO API actual forecast | ahead (horizon not stated) | yes |
| wind_forecast | MW | AESO wind file (OPT) | ahead (horizon not stated) | yes |
| wind_forecast_min / _max | MW | AESO wind file | ahead (horizon not stated) | spread only |
| wind_capacity_mw | MW | AESO wind file (MCR) | ahead | yes |
| wind_actual | MW | AESO wind file | end of hour | no |
| solar_forecast | MW | AESO solar file (OPT) | ahead (horizon not stated) | yes |
| solar_capacity_mw | MW | AESO solar file (MCR) | ahead | no |
| solar_actual | MW | AESO solar file | end of hour | no |

Derived features are listed in `features/build.py` (`FEATURE_COLUMNS`) and the
[model card](model_card.md).
