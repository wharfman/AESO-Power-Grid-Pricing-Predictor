using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using AlbertaPower.Core;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace AlbertaPower.Tests;

public class ApiTests : IClassFixture<ApiTests.Factory>
{
    private readonly HttpClient _client;

    public ApiTests(Factory factory) => _client = factory.CreateClient();

    /// <summary>The API with an in-memory tracker instead of the data branch.</summary>
    public sealed class Factory : WebApplicationFactory<Program>
    {
        protected override void ConfigureWebHost(Microsoft.AspNetCore.Hosting.IWebHostBuilder builder) =>
            builder.ConfigureServices(services =>
            {
                services.RemoveAll<ITrackerSource>();
                services.AddSingleton<ITrackerSource>(new FakeSource());
                services.RemoveAll<WarehouseOptions>();
                services.AddSingleton(new WarehouseOptions { Path = MarketReaderTests.CreateWarehouse() });
            });
    }

    private sealed class FakeSource : ITrackerSource
    {
        public Task<IReadOnlyList<ForecastHour>> LoadAsync(CancellationToken ct = default) =>
            Task.FromResult<IReadOnlyList<ForecastHour>>(
            [
                AccuracyTests.Hour(20, 1, p50: 20, price: 30, yesterday: 25),
                AccuracyTests.Hour(20, 2, p50: 20, price: 40, yesterday: 20),
                AccuracyTests.Hour(21, 1, p50: 25, price: null),
                AccuracyTests.Hour(21, 2, p50: 26, price: null),
            ]);
    }

    [Fact]
    public async Task Latest_returns_the_most_recent_day()
    {
        var day = await _client.GetFromJsonAsync<JsonElement>("/api/forecasts/latest");

        Assert.Equal("2026-12-21", day.GetProperty("issueDate").GetString());
        Assert.Equal(2, day.GetProperty("hours").GetArrayLength());
    }

    [Fact]
    public async Task Forecast_by_date_and_unknown_date()
    {
        var day = await _client.GetFromJsonAsync<JsonElement>("/api/forecasts/2026-12-20");
        Assert.Equal(30, day.GetProperty("hours")[0].GetProperty("poolPrice").GetDouble());

        var missing = await _client.GetAsync("/api/forecasts/2020-01-01");
        Assert.Equal(HttpStatusCode.NotFound, missing.StatusCode);
    }

    [Fact]
    public async Task Forecast_rows_filter_by_issue_date()
    {
        var all = await _client.GetFromJsonAsync<JsonElement>("/api/forecasts");
        var one = await _client.GetFromJsonAsync<JsonElement>("/api/forecasts?from=2026-12-21&to=2026-12-21");

        Assert.Equal(4, all.GetArrayLength());
        Assert.Equal(2, one.GetArrayLength());
    }

    [Fact]
    public async Task Accuracy_scores_settled_hours()
    {
        var s = await _client.GetFromJsonAsync<JsonElement>("/api/accuracy");

        Assert.Equal(2, s.GetProperty("forecastDays").GetInt32());
        Assert.Equal(2, s.GetProperty("scoredHours").GetInt32());
        Assert.Equal(15, s.GetProperty("mae").GetDouble());
    }

    [Fact]
    public async Task Market_returns_utc_days_inclusive()
    {
        var one = await _client.GetFromJsonAsync<JsonElement>("/api/market?from=2026-12-20");
        var two = await _client.GetFromJsonAsync<JsonElement>("/api/market?from=2026-12-20&to=2026-12-21");

        Assert.Equal(2, one.GetArrayLength());
        Assert.Equal(3, two.GetArrayLength());
        Assert.Equal(40.5, one[0].GetProperty("poolPrice").GetDouble());
    }

    [Theory]
    [InlineData("/health")]
    [InlineData("/openapi/v1.json")]
    public async Task Health_and_openapi_respond(string path)
    {
        var response = await _client.GetAsync(path);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }
}
