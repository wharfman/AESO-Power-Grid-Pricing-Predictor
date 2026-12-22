namespace AlbertaPower.Core;

/// <summary>Live accuracy over scorable hours (see <see cref="ForecastHour.Scorable"/>).</summary>
public sealed record AccuracySummary(
    int ForecastDays,
    int ScorableDays,
    int ScoredHours,
    double? Mae,
    double? MaeSameHourYesterday,
    double? P10P90Coverage,
    int SpikeHours,
    int SpikeAlerts,
    int SpikeAlertHits,
    bool ScorecardReady);

public static class Accuracy
{
    /// <summary>models/track.py MAX_LATE_MINUTES: forecasts created later are shown but not scored.</summary>
    public const int MaxLateMinutes = 180;

    /// <summary>models/track.py MIN_SCORED_DAYS: the live scorecard waits for this many scorable days.</summary>
    public const int MinScoredDays = 30;

    /// <summary>features/build.py SPIKE_THRESHOLD, CAD/MWh.</summary>
    public const double SpikeThreshold = 200.0;

    public static AccuracySummary Summarize(IReadOnlyCollection<ForecastHour> hours)
    {
        var scored = hours.Where(h => h.Scorable).ToList();
        var withBaseline = scored.Where(h => h.SameHourYesterday is not null).ToList();
        var scorableDays = scored.Select(h => h.IssueDate).Distinct().Count();
        var spikes = scored.Where(h => h.PoolPrice > SpikeThreshold).ToList();
        return new AccuracySummary(
            ForecastDays: hours.Select(h => h.IssueDate).Distinct().Count(),
            ScorableDays: scorableDays,
            ScoredHours: scored.Count,
            Mae: scored.Count == 0 ? null : scored.Average(h => Math.Abs(h.P50 - h.PoolPrice!.Value)),
            MaeSameHourYesterday: withBaseline.Count == 0 ? null
                : withBaseline.Average(h => Math.Abs(h.SameHourYesterday!.Value - h.PoolPrice!.Value)),
            P10P90Coverage: scored.Count == 0 ? null
                : scored.Count(h => h.PoolPrice >= h.P10 && h.PoolPrice <= h.P90) / (double)scored.Count,
            SpikeHours: spikes.Count,
            SpikeAlerts: scored.Count(h => h.SpikeAlert),
            SpikeAlertHits: spikes.Count(h => h.SpikeAlert),
            ScorecardReady: scorableDays >= MinScoredDays);
    }
}
