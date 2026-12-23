# Alberta Power Forecast

[![tests](https://github.com/wharfman/AESO-Power-Grid-Pricing-Predictor/actions/workflows/tests.yml/badge.svg)](https://github.com/wharfman/AESO-Power-Grid-Pricing-Predictor/actions/workflows/tests.yml)
[![dotnet](https://github.com/wharfman/AESO-Power-Grid-Pricing-Predictor/actions/workflows/dotnet.yml/badge.svg)](https://github.com/wharfman/AESO-Power-Grid-Pricing-Predictor/actions/workflows/dotnet.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![.NET 10](https://img.shields.io/badge/.NET-10-512BD4)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Day-ahead forecasts of the Alberta (AESO) pool price, built as a decision tool for
gas-fired and oil sands cogeneration sites that both buy and sell power.

Every night at midnight it forecasts each hour of the coming day with a P10–P50–P90
price range and the probability of a spike above $200/MWh. It then turns that forecast
into a plan (generate, buy from the pool, or shift load) and shows what the plan is worth
in dollars.

## Features

- **Probabilistic forecasts**: scikit-learn quantile models with conformally
  calibrated ranges and a spike probability, issued at local midnight.
- **Leakage-safe by design**: features use only what was known at issue time. Tests
  enforce it.
- **Honest evaluation**: walk-forward backtest, results by year, compared with naive
  baselines, and a pass/fail scorecard.
- **Decision layer**: spark spread, turbine dispatch and load shifting, settled at
  actual prices against perfect foresight.
- **Live pipeline**: GitHub Actions snapshot AESO forecasts every hour and store one
  forecast per day, never overwritten. A tracker scores each forecast against settled
  prices.
- **Two dashboards**: a Streamlit page for the live forecast and its track record, and a
  Power BI report for the backtest, accuracy and cogeneration savings.
- **.NET API**: an ASP.NET Core API serves the warehouse and the live forecasts as JSON.

## Results

Walk-forward backtest: each month is forecast by a model trained only on earlier data.
Mean absolute error in $/MWh, lower is better.

| Year | Mean price | Model (P50) | Same hour yesterday | Same hour last week |
|---|---|---|---|---|
| 2023 | $133.6 | **81.3** | 112.7 | 134.1 |
| 2024 | $62.8 | **41.6** | 53.8 | 68.1 |
| 2025 | $43.7 | **28.2** | 45.6 | 49.5 |
| 2026 (to Dec 21) | $33.5 | **20.9** | 34.5 | 39.0 |

- The model beats both baselines by 23–39% every year.
- The P10–P90 range holds 82–83% of actual prices (target 80%).
- For an illustrative 100 MW oil sands site, plans built from the forecast save
  $2.7M–$5.9M a year compared with plans built from yesterday's prices. That captures
  62–74% of what perfect foresight would save.

Known weakness: spike alerts. Spikes are now rare (2% of hours in 2026), and the alerts
still lose to a naive baseline. See the [model card](docs/model_card.md) for the full
scorecard and limitations.

## Architecture

```mermaid
flowchart LR
    A[AESO API and files<br/>gas price PDFs] --> B[ingest]
    B --> C[(DuckDB warehouse)]
    C --> D[dbt marts]
    D --> E[point-in-time features]
    E --> F[scikit-learn models]
    F --> G[decision layer]
    F --> H[Power BI: backtest and savings]
    G --> H
    F -. daily forecasts .-> I[data branch]
    I --> K[Streamlit: live forecast]
    I --> J[.NET API]
    C --> J
```

| Folder | Contents |
|---|---|
| [`ingest/`](ingest) | AESO API, wind/solar files and gas price pulls into DuckDB |
| [`transform/`](transform) | dbt models and data tests |
| [`features/`](features) | Point-in-time features |
| [`models/`](models) | Training, backtest, scorecard, live forecast and tracker |
| [`decision/`](decision) | Spark spread, dispatch, savings |
| [`powerbi/`](powerbi/README.md) | Power BI report (PBIP) and its data export |
| [`dotnet/`](dotnet/README.md) | C# forecast API and tests |
| [`app/`](app) | Streamlit live forecast page |

## Getting started

### Prerequisites

- Python 3.11+
- A free AESO API key from the [AESO developer portal](https://developer-apim.aeso.ca/)
- Optional: Power BI Desktop and the .NET 10 SDK

### Installation

```bash
git clone https://github.com/wharfman/AESO-Power-Grid-Pricing-Predictor.git
cd AESO-Power-Grid-Pricing-Predictor
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                  # then add your AESO_API_KEY
```

### Usage

```bash
python -m ingest.aeso --mode backfill                 # 2022 to today (~1.5 min)
dbt build --project-dir transform --profiles-dir transform
python -m models.backtest                             # walk-forward backtest (~5 min)
python -m models.train                                # final model

python powerbi/export.py                              # then open powerbi/AlbertaPower.pbip
streamlit run app/live.py                             # live forecast page
dotnet run --project dotnet/AlbertaPower.Api          # http://localhost:5080
```

### Tests

```bash
pytest && ruff check .
dotnet test dotnet/AlbertaPower.slnx
```

### Live pipeline

Two GitHub Actions workflows write to the [`data` branch](../../tree/data):
`ingest_hourly.yml` snapshots AESO's forecasts every hour, and `forecast_daily.yml`
issues the day's forecast just after midnight and updates the accuracy tracker. To run
them from your fork, add the repository secret `AESO_API_KEY`.

GitHub starts scheduled runs late or skips them when busy, and a forecast made more than
three hours after midnight is not scored. To run them on time, trigger them from an
outside scheduler (for example cron-job.org) with a fine-grained token that has
**Actions: read and write** on this repository only:

```
POST https://api.github.com/repos/<owner>/AESO-Power-Grid-Pricing-Predictor/actions/workflows/<workflow file>/dispatches
Authorization: Bearer <token>
Accept: application/vnd.github+json
Content-Type: application/json

{"ref":"main"}
```

A `204` response means the run started. The built-in schedules stay as a backup: extra
runs are harmless, because a day's forecast is stored once and never overwritten.

The Streamlit page reads the `data` branch directly, so it needs no secrets. To publish
it, deploy `app/live.py` on Streamlit Community Cloud.

## Documentation

- [Model card](docs/model_card.md): method, scorecard, limitations
- [Data dictionary](docs/data_dictionary.md): tables and columns
- [Market notes](docs/market_notes.md): data sources, gas prices, locational pricing
- [Experiments](docs/experiments): pre-registered model changes and their results

## Limitations

- Energy costs only: no transmission, demand charges, carbon or steam value.
- AESO's wind and solar files carry no forecast issue time.
- Alberta plans to replace the single pool price with locational prices (expected
  around 2028). That would break this model's target and inputs; see
  [market notes](docs/market_notes.md#restructured-energy-market-locational-pricing).

## License

[MIT](LICENSE). Data comes from the AESO and the Government of Alberta under their own
terms; see [market notes](docs/market_notes.md).
