# Power BI report

The analysis dashboard: a Power BI Project (`AlbertaPower.pbip`) over the walk-forward
backtest, laid out with four tabs. Live forecasts are not here: they are on the Streamlit
page (`streamlit run app/live.py`), which reads the `data` branch directly.

Every tab has the same dark header with the tab buttons along the top, a date picker at
the top right, and one white card per figure, chart or table, each with a one-line
explanation.

| Tab | Shows | Dates |
|---|---|---|
| Overview | Forecast error vs the same-hour-yesterday guess, share of that error removed, share of prices inside the P10 to P90 range; error by month and by year | All, by default |
| Forecast | Forecast range (P10, P50, P90) vs the settled price and the same-hour-yesterday guess, hour by hour; spike probability; hourly table | Last backtest week, by default |
| Accuracy | Error, error removed, coverage, spike alert precision and recall; error by year; coverage by hour of day against the 80% target; the whole-backtest metrics and the pass/fail scorecard (failures first) | All; the two tables are not date-filtered |
| Cogeneration | Site settings in a row of dropdowns (load, turbine min and max, heat rate, O&M, flexible load, gas price source, fixed gas price); dollars saved vs planning from yesterday's prices and vs perfect foresight; savings by month and year; the plan hour by hour; price vs fuel cost by hour of day | All, by default; pick one day to read that day's plan |

Each tab keeps its own date selection. Power BI has no animated page transitions; the
selected tab is shown in white with a blue underline, and tabs change color on hover.

## Open it

1. From the repo root, after `python -m models.backtest`:
   ```bash
   python powerbi/export.py
   ```
   This writes `powerbi/data/forecasts.csv`, `backtest_metrics.csv` and `scorecard.csv`
   (gitignored) and prints the savings the Cogeneration page should show at its default
   settings.
2. Open `powerbi/AlbertaPower.pbip` in Power BI Desktop (free, Windows).
3. If the repo is not at `C:\Projects\AESO-Power-Grid-Pricing-Predictor`, set the
   `DataFolder` parameter (Transform data → Edit parameters) to your `powerbi\data` folder.
4. Home → Refresh. Check the Cogeneration page against the numbers the export printed
   (all dates, default settings, monthly gas: about $15.3M saved, 67% of perfect foresight).
5. Save. Desktop writes back to the same text files, so changes show up as normal git diffs.

To update after a new backtest: run the export again, then Refresh.

## How it is built

**Data.** `forecasts.csv` holds every hour of the walk-forward backtest. Power Query reads the CSVs from the
`DataFolder` parameter.

**Model** (`AlbertaPower.SemanticModel/definition/*.tmdl`):
- `Forecasts` (fact, one row per hour) → `Date` (calculated calendar on Alberta local date).
- `Backtest Metrics` and `Scorecard`: standalone tables.
- Seven what-if parameter tables (`Site Load`, `Turbine Min`, `Turbine Max`, `Heat Rate`,
  `Gas Price`, `VOM`, `Flexible Load`), each with a `... Value` measure that falls back
  to the default site when nothing is selected.
- `Gas Source`: monthly Alberta price (default) or the fixed `Gas Price` setting.
- Measures on `Forecasts`, by display folder: Accuracy (MAE, skill, coverage), Spikes
  (hours, alerts, precision, recall), Profile (hourly averages), Cogeneration.

**Cogeneration DAX** repeats the Python rules in `decision/`:
- Turbine: maximum when the strategy's price signal (P50, same hour yesterday, or actual
  price) is above fuel cost (heat rate × gas + O&M), else the must-run minimum.
- Flexible load: `shift_<strategy>` in the CSV marks the 3 hours each day the strategy
  moves load out of (-1) and into (+1); the Flex load setting sets how many MW move.
- Fuel cost is worked out per hour, from that hour's `gas_monthly` (or the fixed gas price).
- Cost per hour = generation × fuel cost + (load − generation) × actual price, summed over
  settled hours. Savings are against the same-hour-yesterday plan.

Gas is the monthly Alberta market price (NIT, from NGX) published by the Government of
Alberta under the Open Government Licence - Alberta (`gas_monthly` in the CSV, from
`data/gas_reference_monthly.csv`), or one fixed $/GJ. Daily gas prices (your own AECO
file) are not supported in the report.

**Why a PBIP and not a .pbix:** the report and model are plain text (TMDL and JSON), so
they diff and review like code. The files were written outside Desktop and checked with
Microsoft's `powerbi-report-author validate` and the Power BI modeling engine (the model
loads; every visual field exists). DAX itself is checked only when Desktop refreshes.

## Screenshots

Save page screenshots to `screenshots/` (`overview.png`, `day-forecast.png`,
`accuracy.png`, `cogeneration.png`); the main README shows them.
