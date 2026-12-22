namespace AlbertaPower.Core;

/// <summary>
/// One hour of a stored live forecast, joined with its settled price once known.
/// Mirrors the tracker files written by models/track.py on the data branch.
/// </summary>
/// <param name="HourStartUtc">Target hour (hour beginning, UTC).</param>
/// <param name="IssueDate">Alberta local date the forecast was issued for (at local midnight).</param>
/// <param name="TimeLocal">Target hour in Alberta local time (hour beginning).</param>
/// <param name="HourEnding">Alberta hour ending, 1 to 24.</param>
/// <param name="PoolPrice">Settled pool price; null until the hour settles.</param>
public sealed record ForecastHour(
    DateTimeOffset HourStartUtc,
    DateOnly IssueDate,
    DateTime TimeLocal,
    int HourEnding,
    double P10,
    double P50,
    double P90,
    double PSpike,
    bool SpikeAlert,
    double? PoolPrice,
    double? SameHourYesterday,
    int MinutesAfterIssue,
    bool InputsComplete,
    string ModelVersion)
{
    /// <summary>Same rule as models/track.py `scorable`: settled, complete inputs, on time.</summary>
    public bool Scorable => PoolPrice is not null && InputsComplete && MinutesAfterIssue <= Accuracy.MaxLateMinutes;
}

/// <summary>All hours of one day's forecast.</summary>
public sealed record DailyForecast(
    DateOnly IssueDate,
    int MinutesAfterIssue,
    bool InputsComplete,
    string ModelVersion,
    IReadOnlyList<ForecastHour> Hours)
{
    public static DailyForecast From(IReadOnlyList<ForecastHour> hours)
    {
        var first = hours[0];
        return new DailyForecast(first.IssueDate, first.MinutesAfterIssue, first.InputsComplete, first.ModelVersion, hours);
    }
}
