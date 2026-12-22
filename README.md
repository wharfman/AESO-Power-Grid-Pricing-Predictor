# Alberta Power Forecast

A decision tool for gas-fired and oil sands power users in Alberta: a day-ahead pool
price forecast (P10/P50/P90 and the probability of a price above $200/MWh), tied to
a cogeneration page that shows when to generate, buy, or shift load, and what the
forecast is worth in dollars.

The main frontend is a **Power BI report** ([`powerbi/`](powerbi/README.md)): accuracy,
hourly forecasts, the backtest scorecard, and a cogeneration page with what-if sliders.
A Streamlit app (`app/`) covers the same ground plus the live forecast page and your own
daily gas prices.

> Status: phases 1 to 3 built (backtest, live pipeline, cogeneration layer, Power BI report). Screenshots to come.

## Problem
Gas supplied about 77% of Alberta's 2025 generation, and many oil sands sites run
their own cogeneration, so they both buy and sell power. Whether to run the turbine,
buy from the pool or move flexible load depends on tomorrow's hourly price, and
on how likely a spike is. A single price chart doesn't answer that. A calibrated
range does.

## Result
Walk-forward backtest: each month is forecast by a model trained only on earlier
data. Mean absolute error, $/MWh (lower is better):

| Year | Mean price | Model (P50) | Same hour yesterday | Same hour last week |
|---|---|---|---|---|
| 2023 | $133.6 | **81.3** | 112.7 | 134.1 |
| 2024 | $62.8 | **41.6** | 53.8 | 68.1 |
| 2025 | $43.7 | **28.2** | 45.6 | 49.5 |
| 2026 (to Dec 21) | $33.5 | **20.9** | 34.5 | 39.0 |

The model beats both baselines by 23 to 39% every year, and its conformally
calibrated P10 to P90 range holds 82 to 83% of actual prices (target 80%). Known gap:
spike alerts are weak now that spikes are rare (2% of hours in 2026). Recency
weighting improved the spike probabilities in a pre-registered experiment
([results](docs/experiments/spike_recency.md)), but alerts still lose to the naive
baseline in 2026. Every backtest ends with a pass/fail [scorecard](docs/model_card.md#scorecard)
against minimum bars; the current model fails 26 checks, mostly on spikes. See the [model card](docs/model_card.md).

### What it is worth to a cogeneration site
An illustrative oil sands site (100 MW load, turbine 40 to 130 MW, heat rate
9.5 GJ/MWh, $4/MWh O&M, 10 MW of flexible load moved 3 hours a day, gas at the
monthly Alberta market price)
plans each day from the midnight forecast: run the turbine at maximum when the
forecast is above fuel cost, sell the surplus, and move flexible load out of the
riskiest hours. Every plan is settled at actual prices. Savings vs the same plan
built from same-hour-yesterday prices:

| Year | Saved by our forecast | Saved with perfect foresight | Share captured |
|---|---|---|---|
| 2023 | $2.9M | $4.8M | 62% |
| 2024 | $2.7M | $4.0M | 66% |
| 2025 | $5.9M | $8.0M | 74% |
| 2026 (to Dec 21) | $3.8M | $5.9M | 65% |

Energy costs only (no transmission, demand charges, carbon or steam value). Most of
the value comes from the turbine decision. Gas is the monthly NIT (AECO hub) price from
the Government of Alberta's *Monthly reference price calculations* (Open Government
Licence - Alberta; months not yet published repeat the latest). Try other sites, a fixed
gas price, or your own daily AECO prices on the Cogeneration page.

## How it works
| Folder | Purpose |
|---|---|
| `ingest/` | AESO API (pool price, load) and AESO yearly wind and solar files into DuckDB; monthly Alberta gas price into `data/gas_reference_monthly.csv` |
| `transform/` | dbt models and data tests (DuckDB) |
| `features/` | Point-in-time features: forecast issued at local midnight, only data known then |
| `models/` | Baselines, scikit-learn quantile models, walk-forward backtest |
| `decision/` | Spark spread, dispatch, savings |
| `powerbi/` | Power BI report (PBIP: TMDL model, PBIR pages) and its CSV export |
| `dotnet/` | C#/.NET 10: ASP.NET Core API over the DuckDB warehouse and live forecasts, xUnit tests |
| `app/` | Streamlit app (live forecasts, site calculator with daily gas prices) |
| `tests/` | Leakage, daylight-saving and metric tests |
| `docs/` | [Data dictionary](docs/data_dictionary.md), [model card](docs/model_card.md), [market notes](docs/market_notes.md) |

Design rules: forecast wind and load only, never actuals; no merit order (published
about 60 days late); no MAPE (many hours settle at $0); no random splits; results by year.

## Live pipeline
Two GitHub Actions workflows run the forecast in public:
- **Hourly** (`ingest_hourly.yml`): snapshots AESO's rolling 7-day wind and solar
  forecasts, the load forecast and the generator outage plan, so the record shows
  what was known when.
- **Daily** (`forecast_daily.yml`, just after local midnight): rebuilds the warehouse,
  retrains, issues today's P10/P50/P90 and spike forecast, stores it unchanged, and
  scores past forecasts against settled prices.

Everything is written to the [`data` branch](../../tree/data), and the app's **Live**
page reads it from there. Late or incomplete forecasts are shown but not scored.

To enable: add the repository secret `AESO_API_KEY` (Settings → Secrets and
variables → Actions). To publish the app, deploy `app/Home.py` on
[Streamlit Community Cloud](https://streamlit.io/cloud).

## Forecast API (.NET)
`dotnet/` holds a C# solution (.NET 10), run locally:
- **`AlbertaPower.Api`** (ASP.NET Core minimal API, OpenAPI at `/openapi/v1.json`):
  - `GET /api/market?from=&to=`: settled hours from the DuckDB warehouse
    (`fct_hourly_market`: price, load, wind/solar, outages), UTC dates, read-only;
  - `GET /api/forecasts`, `/api/forecasts/latest`, `/api/forecasts/{date}`: live forecasts
    from the tracker files on the `data` branch;
  - `GET /api/accuracy`: live MAE vs same hour yesterday on scorable hours.

  The Power BI **Live** page reads the forecast endpoints.
- **`AlbertaPower.Core`** (shared) and **`AlbertaPower.Tests`** (xUnit: a real tracker
  file as fixture, a temporary DuckDB warehouse, the scoring rule, the API endpoints).

```bash
dotnet test dotnet/AlbertaPower.slnx
dotnet run --project dotnet/AlbertaPower.Api      # http://localhost:5080/api/market?from=2026-12-01
```
The warehouse path is `Warehouse:Path` in `appsettings.json` (relative to the API
project folder). The API opens the file read-only per request; it cannot open it while a
Python backfill or `dbt build` is writing. `.github/workflows/dotnet.yml` runs the tests.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                  # add AESO_API_KEY (free, self-serve)
python -m ingest.aeso --mode backfill                 # 2022 to today, about 1.5 minutes
dbt build --project-dir transform --profiles-dir transform
python -m models.backtest                             # about 5 minutes
python -m models.train
python -m ingest.gas_reference                        # optional: refresh the committed monthly gas prices
python powerbi/export.py                              # then open powerbi/AlbertaPower.pbip
streamlit run app/Home.py                             # optional
pytest
```

## What locational pricing would break
Alberta's market surveillance agency expects locational prices to replace the single
pool price in 2028 (earlier sources said mid-2027). This model forecasts one
province-wide price from province-wide inputs, so the target, the features, the
price history and the dispatch math would all need location-specific versions.
Details in [market notes](docs/market_notes.md).

## Roadmap
1. ~~Apply-ready: historical data, baselines, one scikit-learn model, Streamlit page, README.~~
2. ~~Live pipeline: scheduled ingestion, stored forecasts, public accuracy tracker.~~
3. ~~Oil and gas layer: cogeneration page and Power BI report.~~
4. Databricks port.
