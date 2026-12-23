# Forecast API (.NET)

A C# / .NET 10 solution that serves the warehouse and the live forecasts over HTTP. It
runs locally and serves JSON to any client; the dashboards read their files directly.

| Project | Purpose |
|---|---|
| `AlbertaPower.Api` | ASP.NET Core minimal API, OpenAPI document at `/openapi/v1.json`, health check at `/health` |
| `AlbertaPower.Core` | Tracker reader (Parquet.Net), warehouse reader (DuckDB.NET), accuracy summary |
| `AlbertaPower.Tests` | xUnit: real tracker file as fixture, temporary DuckDB warehouse, API integration tests |

## Run

```bash
dotnet test dotnet/AlbertaPower.slnx
dotnet run --project dotnet/AlbertaPower.Api     # http://localhost:5080
```

## Endpoints

| Endpoint | Returns |
|---|---|
| `GET /api/market?from=2026-12-01&to=2026-12-21` | Settled hours from `fct_hourly_market` (price, load, wind/solar, outages). UTC dates; `to` is inclusive and optional. |
| `GET /api/forecasts?from=&to=` | Every live forecast hour, with the settled price once known |
| `GET /api/forecasts/latest` | The most recent day's forecast |
| `GET /api/forecasts/{date}` | One day's forecast by Alberta local date |
| `GET /api/accuracy` | Live MAE vs same hour yesterday, on scorable hours only |

## Configuration (`appsettings.json`)

- `Warehouse:Path`: the DuckDB file built by ingest and dbt, relative to the API project
  folder (default `../../data/warehouse.duckdb`). It is opened read-only per request, so
  it cannot be read while a Python backfill or `dbt build` is writing to it. The
  DuckDB.NET version must match the Python `duckdb` version that wrote the file.
- `LiveData:BaseUrl`: the `data` branch on raw.githubusercontent.com. Set
  `LiveData:LocalDir` to read a local `live_data/` folder instead.

The scoring rule in `Accuracy.cs` (180 minutes late at most, complete inputs, 30 days
before a scorecard) repeats `models/track.py`; change both together.
