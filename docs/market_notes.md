# Alberta market notes

## Context
- Gas supplied about 77% of Alberta's 2025 generation, so AECO gas sets the
  marginal cost in most hours.
- Many oil sands sites run cogeneration and both buy and sell power.
- Price floor $0/MWh, cap $999.99/MWh. The share of $0 hours rose from 0.5% (2023)
  to 8% (2025) and 11% (2026 to date).
- Average price fell from $134/MWh (2023) to $63 (2024), $44 (2025) and $34 (2026 to date).

## Alberta time change (November 2026)
Alberta moved to permanent UTC-6 ("Alberta Time") on 2026-11-01, so clocks no longer
change. Effects on this project:
- **Timestamps:** all joins are on UTC, so the data is unaffected. Local-time parsing
  (the AESO 7-day reports) needs tzdata >= 2026.6; older time zone data would put
  every winter hour off by one.
- **Model:** winter 2026-27 is the first winter where local clock time is an hour
  later relative to the sun than in the training years. Clock-driven demand (work
  hours) and sun-driven supply (solar) now line up differently in winter, so
  `hour_local` means something slightly different than in training. Watch winter
  live accuracy, especially around the morning and evening peaks.
- **Live forecasts:** local midnight is now 06:00 UTC all year.

## Data source decisions
- **Pool price and load:** AESO API gateway (`apimgw.aeso.ca`, `API-KEY` header).
  History back to 2001, so the bulk CSV backfill is not needed.
- **Wind and solar:** AESO yearly forecast vs actual files (2022 onward), linked
  from the AESO wind and solar forecasting page. No forecast issue time in the files.
  Live forecasts use AESO's rolling 7-day reports instead, snapshotted hourly with
  their capture time (assumed hour beginning, Alberta local, like the yearly files;
  check against the yearly file once AESO posts December 2026).
- **Generator outages:** AESO API `aiesgencapacity-api/v1/AIESGenCapacity`
  (same key), hourly outage MW and available capability by fuel and technology,
  2022 to about two years ahead, at most 31 days per request (`endDate`
  exclusive). Past hours hold the final record, not what was known in advance,
  so features use only the hour before the issue time. The live snapshot keeps
  AESO's forward outage plan with its capture time, for a later test of planned
  outages.
- **Intertie capability (ATC):** not ingested. The public ATC report
  (itc.aeso.ca, hourly from 1999, 100 days per request) is a web app whose API
  key is embedded in the page, which is not meant for reuse. AESO's API gateway
  lists an Interchange Capability Report, but its path is only on the developer
  portal (developer-apim.aeso.ca, sign-in needed). Limits bound imports in about
  5% of 2025 hours (AESO 2025 market statistics).
- **Weather:** not used yet. Open-Meteo day-ahead forecasts exist for temperature
  from 2021, but for wind only from 2024.
- **AECO daily gas price:** no ingested source (decided December 2026). The daily
  AECO index belongs to ICE NGX and is licensed through NGX, NGI and Platts; free
  pages (for example Gas Alberta's) show only the current and prior month, with no
  download or reuse rights. `decision.spark_spread.read_daily_gas` still parses the
  user's own daily AECO CSV (`date`, `price`; gas day 08:00 to 08:00 Alberta time),
  but no dashboard offers the upload since the Streamlit cogeneration page was removed.
- **Monthly gas price (used):** the Government of Alberta's *Monthly reference price
  calculations* (open.alberta.ca, one PDF a month from 2018, Open Government Licence -
  Alberta) give the monthly "Alberta Market Price from NGX" (NIT, $/GJ) and the Gas
  Reference Price (market price less intra-Alberta transport; royalty field price).
  `ingest/gas_reference.py` writes both to `data/gas_reference_monthly.csv`; the
  cogeneration calculations use the market price as the site's gas cost. Each PDF
  appears about seven weeks after its month, so the latest months repeat the last
  published price. Monthly averages miss intra-month gas spikes. Gas is still not a
  model input.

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
