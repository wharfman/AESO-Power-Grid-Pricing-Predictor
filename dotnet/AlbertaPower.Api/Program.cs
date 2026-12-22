using AlbertaPower.Api;
using AlbertaPower.Core;

var builder = WebApplication.CreateBuilder(args);

var liveData = builder.Configuration.GetSection("LiveData").Get<LiveDataOptions>() ?? new LiveDataOptions();
builder.Services.AddSingleton(liveData);
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddHttpClient<ITrackerSource, TrackerSource>();
var warehouse = builder.Configuration.GetSection("Warehouse").Get<WarehouseOptions>() ?? new WarehouseOptions();
// A relative path is relative to this project folder (where dotnet run starts the API).
warehouse.Path = Path.GetFullPath(warehouse.Path, builder.Environment.ContentRootPath);
builder.Services.AddSingleton(warehouse);
builder.Services.AddSingleton<MarketReader>();
builder.Services.AddMemoryCache();
builder.Services.AddSingleton<ForecastStore>();
builder.Services.AddOpenApi();
builder.Services.AddHealthChecks();

var app = builder.Build();

app.MapOpenApi();
app.MapHealthChecks("/health");

var api = app.MapGroup("/api").WithTags("Forecasts");

api.MapGet("/forecasts", async (ForecastStore store, DateOnly? from, DateOnly? to, CancellationToken ct) =>
        (await store.HoursAsync(ct))
            .Where(h => (from is null || h.IssueDate >= from) && (to is null || h.IssueDate <= to))
            .ToList())
    .WithSummary("Every stored live forecast hour, with the settled price once known (one row per hour).");

api.MapGet("/forecasts/latest", async (ForecastStore store, CancellationToken ct) =>
        (await store.DaysAsync(ct)) is { Count: > 0 } days ? Results.Ok(days[^1]) : Results.NotFound())
    .WithSummary("The most recent day's forecast.");

api.MapGet("/forecasts/{date}", async (DateOnly date, ForecastStore store, CancellationToken ct) =>
        (await store.DaysAsync(ct)).FirstOrDefault(d => d.IssueDate == date) is { } day
            ? Results.Ok(day)
            : Results.NotFound())
    .WithSummary("One day's forecast by Alberta local date (yyyy-MM-dd).");

api.MapGet("/accuracy", async (ForecastStore store, CancellationToken ct) =>
        Accuracy.Summarize((await store.HoursAsync(ct)).ToList()))
    .WithSummary("Live accuracy on scorable hours: settled, complete inputs, created within 180 minutes of issue.");

app.MapGet("/api/market", async (MarketReader market, DateOnly from, DateOnly? to, CancellationToken ct) =>
        await market.ReadAsync(
            from.ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc),
            (to ?? from).AddDays(1).ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc),
            ct))
    .WithTags("Market")
    .WithSummary("Settled hours from the DuckDB warehouse (fct_hourly_market), UTC dates from..to inclusive.");

app.Run();

/// <summary>Entry point, public for integration tests.</summary>
public partial class Program;
