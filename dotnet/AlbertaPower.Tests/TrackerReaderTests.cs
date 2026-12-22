using AlbertaPower.Core;

namespace AlbertaPower.Tests;

/// <summary>Reads a real tracker file from the data branch (December 22, 2026; written by pandas).</summary>
public class TrackerReaderTests
{
    private static async Task<IReadOnlyList<ForecastHour>> Fixture()
    {
        await using var stream = File.OpenRead(Path.Combine("Fixtures", "tracker-2026-12.parquet"));
        return await TrackerReader.ReadAsync(stream);
    }

    [Fact]
    public async Task Reads_every_hour_of_the_issued_day()
    {
        var hours = await Fixture();

        Assert.Equal(24, hours.Count);
        Assert.All(hours, h => Assert.Equal(new DateOnly(2026, 12, 22), h.IssueDate));
        Assert.Equal(Enumerable.Range(1, 24), hours.Select(h => h.HourEnding));
    }

    [Fact]
    public async Task Local_time_is_utc_minus_six_from_the_data()
    {
        var first = (await Fixture())[0];

        Assert.Equal(new DateTimeOffset(2026, 12, 22, 6, 0, 0, TimeSpan.Zero), first.HourStartUtc);
        Assert.Equal(new DateTime(2026, 12, 22, 0, 0, 0), first.TimeLocal);
    }

    [Fact]
    public async Task Values_match_pandas()
    {
        var hours = await Fixture();
        var first = hours[0];

        Assert.Equal(22.119739, first.P50, 6);
        Assert.Equal(18.19, first.PoolPrice);
        Assert.Equal(18.63, first.SameHourYesterday);
        Assert.Equal(507, first.MinutesAfterIssue);
        Assert.False(first.InputsComplete);
        Assert.Equal("510b3feaa6b4", first.ModelVersion);
    }

    [Fact]
    public async Task Unsettled_hours_have_no_price_and_late_forecasts_are_not_scorable()
    {
        var hours = await Fixture();

        Assert.Equal(9, hours.Count(h => h.PoolPrice is not null)); // pandas NaN -> null
        Assert.Null(hours[^1].PoolPrice);
        Assert.DoesNotContain(hours, h => h.Scorable); // 507 minutes late, incomplete inputs
    }
}
