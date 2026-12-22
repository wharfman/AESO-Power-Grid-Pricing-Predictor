using AlbertaPower.Core;

namespace AlbertaPower.Tests;

public class AccuracyTests
{
    internal static ForecastHour Hour(
        int day, int hourEnding, double p50, double? price, double? yesterday = null,
        int minutesLate = 20, bool complete = true, bool alert = false) =>
        new(
            HourStartUtc: new DateTimeOffset(2026, 12, day, 5 + hourEnding, 0, 0, TimeSpan.Zero),
            IssueDate: new DateOnly(2026, 12, day),
            TimeLocal: new DateTime(2026, 12, day, hourEnding - 1, 0, 0),
            HourEnding: hourEnding,
            P10: p50 - 10,
            P50: p50,
            P90: p50 + 10,
            PSpike: alert ? 0.5 : 0.01,
            SpikeAlert: alert,
            PoolPrice: price,
            SameHourYesterday: yesterday,
            MinutesAfterIssue: minutesLate,
            InputsComplete: complete,
            ModelVersion: "test");

    [Fact]
    public void Scores_only_settled_complete_on_time_hours()
    {
        var hours = new[]
        {
            Hour(1, 1, p50: 20, price: 30, yesterday: 25),  // scored, error 10, outside band edge? 30 is P90 -> inside
            Hour(1, 2, p50: 20, price: 40, yesterday: 20),  // scored, error 20, above P90
            Hour(2, 1, p50: 20, price: 99, minutesLate: 181), // late
            Hour(3, 1, p50: 20, price: 99, complete: false),  // incomplete inputs
            Hour(4, 1, p50: 20, price: null),                 // not settled
        };

        var s = Accuracy.Summarize(hours);

        Assert.Equal(4, s.ForecastDays);
        Assert.Equal(1, s.ScorableDays);
        Assert.Equal(2, s.ScoredHours);
        Assert.Equal(15, s.Mae);
        Assert.Equal(12.5, s.MaeSameHourYesterday);
        Assert.Equal(0.5, s.P10P90Coverage);
        Assert.False(s.ScorecardReady);
    }

    [Fact]
    public void Counts_spikes_and_alert_hits()
    {
        var hours = new[]
        {
            Hour(1, 1, p50: 150, price: 250, alert: true),  // spike, alerted
            Hour(1, 2, p50: 150, price: 300),                // spike, missed
            Hour(1, 3, p50: 150, price: 100, alert: true),  // false alarm
        };

        var s = Accuracy.Summarize(hours);

        Assert.Equal(2, s.SpikeHours);
        Assert.Equal(2, s.SpikeAlerts);
        Assert.Equal(1, s.SpikeAlertHits);
    }

    [Fact]
    public void Empty_tracker_has_no_metrics()
    {
        var s = Accuracy.Summarize([]);

        Assert.Equal(0, s.ScoredHours);
        Assert.Null(s.Mae);
        Assert.Null(s.P10P90Coverage);
    }
}
