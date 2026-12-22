# Power BI report

The same numbers as the Streamlit app, as a Power BI report: forecast accuracy by
year, the pass/fail scorecard, and the dollar value of the forecast for a
cogeneration site. Save the finished report here as `alberta_power.pbix`, with
screenshots in `screenshots/`.

## 1. Export the data

From the repo root, after `python -m models.backtest`:

```bash
python powerbi/export.py
```

This writes CSV files to `powerbi/data/` (gitignored; regenerate any time):

| File | Grain | What it holds |
|---|---|---|
| `market.csv` | hour | Actual prices, load, wind and solar (forecast and actual) from `fct_hourly_market` |
| `forecasts.csv` | hour | P10/P50/P90, spike probability and alert, baselines, actual price. `source` = `backtest` or `live` (live forecasts replace backtest rows for the same hour) |
| `cogeneration.csv` | settled hour | Plan from our forecast (generation, pool import(+)/export(-), shifted load) and hourly cost of each strategy: `cost_forecast`, `cost_baseline`, `cost_perfect` |
| `backtest_metrics.csv` | year | MAE, pinball loss, coverage, spike metrics per year |
| `scorecard.csv` | check × group | Pass/fail benchmarks by year, season and hour |

Every hourly file has `hour_start_utc` (join key), `time_local`, `date_local` and
`hour_ending` (Alberta time, for display). Cogeneration costs use the default site in
`decision/dispatch.py` (`DEFAULT_SITE`, gas `DEFAULT_GAS`); for other sites use the
Streamlit Cogeneration page, or change those values and export again.

## 2. Load and model

1. Power BI Desktop → Get data → Text/CSV, load each file. In Power Query set
   `hour_start_utc` and `time_local` to Date/Time, `date_local` to Date.
2. Add a date table (Modeling → New table) and mark it as the date table:
   ```DAX
   Date = ADDCOLUMNS (
       CALENDAR ( MIN ( market[date_local] ), MAX ( market[date_local] ) ),
       "Year", YEAR ( [Date] ),
       "Month", FORMAT ( [Date], "YYYY-MM" )
   )
   ```
3. Relationships (single direction):
   - `Date[Date]` 1 → * `market[date_local]`
   - `market[hour_start_utc]` 1 → * `forecasts[hour_start_utc]`
   - `market[hour_start_utc]` 1 → * `cogeneration[hour_start_utc]`

## 3. Measures

Settled hours only; never MAPE (many hours settle at $0).

```DAX
MAE Forecast = AVERAGEX ( FILTER ( forecasts, NOT ISBLANK ( forecasts[pool_price] ) ),
    ABS ( forecasts[pool_price] - forecasts[p50] ) )

MAE Same Hour Yesterday = AVERAGEX (
    FILTER ( forecasts, NOT ISBLANK ( forecasts[pool_price] )
        && NOT ISBLANK ( forecasts[same_hour_yesterday] ) ),
    ABS ( forecasts[pool_price] - forecasts[same_hour_yesterday] ) )

MAE Skill = 1 - DIVIDE ( [MAE Forecast], [MAE Same Hour Yesterday] )

P10-P90 Coverage = DIVIDE (
    COUNTROWS ( FILTER ( forecasts, NOT ISBLANK ( forecasts[pool_price] )
        && forecasts[pool_price] >= forecasts[p10] && forecasts[pool_price] <= forecasts[p90] ) ),
    COUNTROWS ( FILTER ( forecasts, NOT ISBLANK ( forecasts[pool_price] ) ) ) )

Spike Hours = COUNTROWS ( FILTER ( forecasts, forecasts[pool_price] > 200 ) )

Saved vs Baseline = SUM ( cogeneration[cost_baseline] ) - SUM ( cogeneration[cost_forecast] )

Perfect Foresight Savings = SUM ( cogeneration[cost_baseline] ) - SUM ( cogeneration[cost_perfect] )

Share of Perfect = DIVIDE ( [Saved vs Baseline], [Perfect Foresight Savings] )

Cumulative Saved = CALCULATE ( [Saved vs Baseline],
    FILTER ( ALLSELECTED ( 'Date' ), 'Date'[Date] <= MAX ( 'Date'[Date] ) ) )
```

## 4. Pages

Use the app's colours: forecast `#257de0`, actual `#f47230`, baseline `#00b894`.
One value axis per chart. Put a `Date[Year]` slicer at the top of each page.

1. **Overview.** Cards: MAE Forecast, MAE Skill, P10-P90 Coverage, Spike Hours.
   Line chart of `forecasts[p50]` and `forecasts[pool_price]` by `time_local`.
2. **Accuracy.** Matrix from `backtest_metrics.csv` (year × metric). Table from
   `scorecard.csv` with conditional formatting on `result` (icon plus text, not colour alone).
3. **Cogeneration.** Cards: Saved vs Baseline, Share of Perfect. Line chart of
   Cumulative Saved by `Date[Date]`. Column chart of `cogeneration[net_import_mw]`
   by `hour_ending` for one selected day.
4. **Market.** Load and net load forecast vs price by month; wind and solar forecast
   vs actual (one chart each).

To refresh: run the export again, then Home → Refresh.
