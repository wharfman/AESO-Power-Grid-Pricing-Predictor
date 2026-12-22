# Power BI report

The main frontend: a Power BI Project (`AlbertaPower.pbip`) with five pages.

| Page | Shows |
|---|---|
| Overview | MAE of the forecast vs same hour yesterday by month and year, skill, P10-P90 coverage. Year slicer. |
| Day forecast | P10/P50/P90, actual and baseline by hour ending; spike probability. Average over the selected dates, or one day. |
| Accuracy | Backtest metrics by year and method; the pass/fail scorecard with Result and grouping slicers. |
| Live | Live forecasts from the forecast API (`dotnet/AlbertaPower.Api`): P10/P50/P90 vs settled price by local hour, live MAE vs same hour yesterday on scorable hours. Empty when the API is not reachable. |
| Cogeneration | What-if sliders for the site (load, turbine min/max, heat rate, gas, O&M, flexible load); dollars saved by planning from our forecast vs same hour yesterday vs perfect foresight; cumulative and yearly savings; hourly pool position and price vs fuel cost. |

## Open it

1. From the repo root, after `python -m models.backtest`:
   ```bash
   python powerbi/export.py
   ```
   This writes `powerbi/data/forecasts.csv`, `backtest_metrics.csv` and `scorecard.csv`
   (gitignored) and prints the savings the Cogeneration page should show at its default
   sliders.
2. Open `powerbi/AlbertaPower.pbip` in Power BI Desktop (free, Windows).
3. If the repo is not at `C:\Projects\AESO-Power-Grid-Pricing-Predictor`, set the
   `DataFolder` parameter (Transform data → Edit parameters) to your `powerbi\data` folder.
4. Home → Refresh. Check the Cogeneration page against the numbers the export printed
   (all dates, default sliders, monthly gas: about $15.3M saved, 67% of perfect foresight).
5. Save. Desktop writes back to the same text files, so changes show up as normal git diffs.

To update: run the export again (it picks up new live forecasts from the `data` branch),
then Refresh.

## Live page and the forecast API

The `Live Forecasts` table calls `GET api/forecasts` on the `ApiBaseUrl` parameter
(default `http://localhost:5080/`, the API run locally with
`dotnet run --project dotnet/AlbertaPower.Api`). Start the API before refreshing. If the API cannot be reached the table is empty and the rest still refreshes.
The first refresh asks how to connect to the URL: choose Anonymous.

## How it is built

**Data.** `forecasts.csv` holds every forecast hour: the walk-forward backtest, replaced by
live forecasts where both exist (`source` column). Power Query reads the CSVs from the
`DataFolder` parameter.

**Model** (`AlbertaPower.SemanticModel/definition/*.tmdl`):
- `Forecasts` (fact, one row per hour) → `Date` (calculated calendar on Alberta local date).
- `Backtest Metrics` and `Scorecard`: standalone tables.
- Seven what-if parameter tables (`Site Load`, `Turbine Min`, `Turbine Max`, `Heat Rate`,
  `Gas Price`, `VOM`, `Flexible Load`), each with a `... Value` measure that falls back
  to the default site when nothing is selected.
- `Gas Source`: monthly Alberta price (default) or the fixed `Gas Price` slider.
- Measures on `Forecasts`, by display folder: Accuracy (MAE, skill, coverage), Spikes
  (hours, alerts, precision, recall), Profile (hourly averages), Cogeneration.

**Cogeneration DAX** repeats the Python rules in `decision/`:
- Turbine: maximum when the strategy's price signal (P50, same hour yesterday, or actual
  price) is above fuel cost (heat rate × gas + O&M), else the must-run minimum.
- Flexible load: `shift_<strategy>` in the CSV marks the 3 hours each day the strategy
  moves load out of (-1) and into (+1); the slider sets how many MW move.
- Fuel cost is worked out per hour, from that hour's `gas_monthly` (or the fixed slider).
- Cost per hour = generation × fuel cost + (load − generation) × actual price, summed over
  settled hours. Savings are against the same-hour-yesterday plan.

Gas is the monthly Alberta market price (NIT, from NGX) published by the Government of
Alberta under the Open Government Licence - Alberta (`gas_monthly` in the CSV, from
`data/gas_reference_monthly.csv`), or one fixed $/GJ. Daily gas prices (your own AECO
file) are only in the Streamlit Cogeneration page.

**Why a PBIP and not a .pbix:** the report and model are plain text (TMDL and JSON), so
they diff and review like code. The files were written outside Desktop and checked with
Microsoft's `powerbi-report-author validate` and the Power BI modeling engine (the model
loads; every visual field exists). DAX itself is checked only when Desktop refreshes.

## Screenshots

Save page screenshots to `screenshots/` (`overview.png`, `day-forecast.png`,
`accuracy.png`, `cogeneration.png`); the main README shows them.
