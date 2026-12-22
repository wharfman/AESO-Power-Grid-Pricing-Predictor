# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

## What this is

A 24-hour-ahead Alberta (AESO) pool price forecaster built as a **decision tool for gas-fired / oil sands power users** (cogeneration sites that both buy and sell power), not a generic price dashboard. Outputs per hour: P10/P50/P90 and P(price > $200/MWh). The decision layer turns forecasts into generate / buy / shift-load actions and dollar savings.

Status: phase 1 done (ingest backfill, dbt, features, models, backtest, Streamlit Forecast + Accuracy pages). Phase 2/3 functions still raise `NotImplementedError`; their tests are module-level `pytest.mark.skip` until implemented (remove the skip when implementing).

Build phases (README roadmap): 1) historical data + baselines + one scikit-learn model + Streamlit + README; 2) live pipeline (scheduled ingest, stored forecasts, accuracy tracker); 3) cogeneration page + Power BI; 4) Databricks port.

## Commands

```bash
pip install -e ".[dev]"                      # installs ingest/features/models/decision as packages + pytest, ruff, dbt-duckdb
pytest                                       # all tests
pytest tests/test_dst.py::test_spring_forward_day_has_23_hours   # single test
ruff check .                                 # lint (CI runs this)
dbt build --project-dir transform --profiles-dir transform       # needs transform/profiles.yml (copy from .example)
streamlit run app/Home.py
python -m ingest.aeso --mode backfill       # 2022→today into DuckDB raw_* tables (~20s); incremental is phase 2
python -m models.backtest                    # walk-forward backtest → artifacts/backtest_*.{parquet,csv} (~5 min)
python -m models.train                       # fit on all data → artifacts/model.joblib
python -m models.predict                     # phase 2: issue + store next forecast
python -m models.backtest --score-live       # phase 2: score stored forecasts for the accuracy tracker
```

Run everything from the repo root (relative paths for `data/`, `artifacts/`). Use `.venv`. Secrets live in `.env` (gitignored; template `.env.example`): `AESO_API_KEY`, `WAREHOUSE_PATH` (DuckDB file, default `data/warehouse.duckdb`). `transform/profiles.yml` is committed (no secrets; reads `WAREHOUSE_PATH`).

AESO API: gateway `https://apimgw.aeso.ca/public/...`, key in header `API-KEY` (not `X-API-Key`, not `api.aeso.ca`). Pool price and load history go back to 2001. Wind/solar come from yearly CSVs scraped from the AESO wind/solar forecasting page (filenames carry version suffixes like `Wind_Data_2025-v5.csv`; headers vary in quoting and trailing spaces).

## Architecture / data flow

`ingest/` (raw pulls → `data/raw`, DuckDB) → `transform/` (dbt on DuckDB: `staging/stg_*` views → `marts/fct_hourly_market`, actuals only) → `features/build.py` (point-in-time features per forecast issue time) → `models/` (train / backtest / predict; artifacts in `artifacts/`) → `decision/` (spark spread, dispatch, savings) → `app/` (Streamlit multipage: Forecast, Accuracy, Anomalies, Cogeneration) and `powerbi/`.

The marts hold actuals; **all leakage control happens in `features/`**, not in dbt.

Forecast convention: issued at **local midnight** (`features.calendar.issue_time`) for every hour of that local day (23/24/25 rows, `horizon_h` 1..25). Price features may only use hours with `hour_start_utc < issue_time`. `build_features(market)` takes a UTC-indexed market frame and returns one row per target hour with `issue_time`, `FEATURE_COLUMNS`, and targets `pool_price`/`spike`. `models/train.py` `fit`/`predict` are shared by train and backtest; `fit` holds out the last 90 days to set the conformal band adjustment (`interval_adjust`) and the F1-optimal spike alert threshold (`spike_threshold`), then refits on everything. The spike classifier uses `SPIKE_RECENCY` (half-life 180 days), adopted via `models/experiment_spike_recency.py` (pre-registered pass/fail rules; report in `docs/experiments/`). Change modelling choices the same way: state the rule before running, keep the baseline variant, adopt only on a pass. Backtest = monthly retrain, expanding window, first 12 months train-only. Training starts 2022 (first year of AESO wind/solar files).

GitHub Actions: `tests.yml` (ruff + pytest on push/PR). `ingest_hourly.yml` and `forecast_daily.yml` are `workflow_dispatch` only; their cron schedules are commented out until the code is implemented.

## Rules that are easy to get wrong

- **No leakage.** Features may only use what was known at forecast issue time: AESO *forecast* wind/solar and load (never actuals), archived weather *forecasts* (Open-Meteo, never observations), price lags settled before issue time, latest AECO gas published before issue time. **Merit order is published with a ~60-day lag and must never be a model input** (analysis only). `tests/test_leakage.py` enforces this.
- **Time.** Join on UTC (`hour_start_utc`); derive Alberta local hour-ending (HE01–HE24, `America/Edmonton`) for display/features. Spring DST day has 23 hours, fall has 25. Lags are UTC offsets, not local clock. `tests/test_dst.py`.
- **Models are scikit-learn, not LightGBM** (user's choice): one `HistGradientBoostingRegressor(loss="quantile")` per quantile + calibrated `HistGradientBoostingClassifier` for the spike probability.
- **Metrics:** MAE, pinball loss, P10–P90 coverage, spike precision/recall. **Never MAPE** (~8% of 2025 hours settled at $0). Price bounds are $0 floor and $999.99 cap.
- **Evaluation:** rolling-window backtest only, never a random split; report results **by year** (2025 prices ~30% below 2024).
- **Baselines:** same hour yesterday, same hour last week. AESO's own forecast is two hours ahead, so compare against it only at that horizon.
- **Forecasts are stored with their issue time and never overwritten** (needed for the live accuracy tracker).
- **Decision math:** fuel cost ($/MWh) = heat rate (GJ/MWh) × AECO gas ($/GJ) [+ VOM]; spark spread = pool price − fuel cost. Savings settle every plan at actual prices and compare our forecast vs baseline vs perfect foresight (the upper bound).
- **Data sources:** the AESO API covers all price/load history (no bulk CSV needed). Wind/solar forecast vs actual are yearly file downloads on aeso.ca, not API, and carry no forecast issue time (documented limitation). AECO gas is deliberately not a model input until phase 3 (user decision); record the source and its terms in `docs/market_notes.md` when chosen.
- **Market change:** locational pricing is expected to replace the single pool price (~2028; earlier sources said mid-2027). Document what it breaks in `docs/market_notes.md` / README.
