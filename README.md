# Alberta Power Forecast

A decision tool for gas-fired and oil sands power users in Alberta: a 24-hour pool
price forecast (P10/P50/P90 and spike probability) tied to a cogeneration page
that shows when to generate, buy, or shift load, and what the forecast is worth
in dollars.

> Status: scaffold. Screenshot and live link to come.

## Problem
_TBD_

## Result
_TBD: backtest table by year vs baselines._

## How it works
| Folder | Purpose |
|---|---|
| `ingest/` | AESO API and history, Open-Meteo weather forecasts, AECO gas |
| `transform/` | dbt models and data tests (DuckDB) |
| `features/` | Point-in-time feature builder (no leakage) |
| `models/` | Baselines, scikit-learn training, rolling backtest, prediction |
| `decision/` | Spark spread, dispatch, savings |
| `app/` | Streamlit app |
| `powerbi/` | Power BI report and screenshots |
| `tests/` | Leakage, daylight-saving, metric and decision tests |
| `docs/` | Data dictionary, model card, market notes |

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                                  # add AESO_API_KEY
cp transform/profiles.yml.example transform/profiles.yml
pytest
streamlit run app/Home.py
```

## What locational pricing would break
_See docs/market_notes.md._

## Roadmap
1. Apply-ready: historical data, baselines, one scikit-learn model, Streamlit page, README.
2. Live pipeline: scheduled ingestion, stored forecasts, public accuracy tracker.
3. Oil and gas layer: cogeneration page and Power BI report.
4. Databricks port.
