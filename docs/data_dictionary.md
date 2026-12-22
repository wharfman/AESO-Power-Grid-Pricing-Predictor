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
| outage_thermal_mw | MW | AESO API AIES gen capacity (gas and coal, operating outage) | final record, no issue time | no (tested, not adopted; hour before issue only) |
| available_dispatchable_mw | MW | AESO API AIES gen capacity (all but wind and solar) | final record, no issue time | no (tested, not adopted; hour before issue only) |

Derived features are listed in `features/build.py` (`FEATURE_COLUMNS`) and the
[model card](model_card.md).

`data/gas_reference_monthly.csv` (`ingest/gas_reference.py`): one row per month, from
the Government of Alberta's *Monthly reference price calculations* (Open Government
Licence - Alberta). Used only by the cogeneration calculations, never as a model input.

| Column | Units | Meaning |
|---|---|---|
| month | first day of month | gas month |
| market_price | CAD/GJ | Alberta Market Price from NGX (NIT); the site's gas price |
| reference_price | CAD/GJ | Gas Reference Price: market price less intra-Alberta transport (royalties) |
| source | URL | the month's PDF |
