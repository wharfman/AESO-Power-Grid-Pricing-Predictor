using System.Text.Json.Serialization;
using Parquet.Serialization;

namespace AlbertaPower.Core;

/// <summary>
/// Reads a tracker file (tracker/YYYY-MM.parquet on the data branch, written by pandas).
/// </summary>
/// <remarks>
/// Local times are derived from the data rather than a time zone database: the issue time
/// is Alberta local midnight, which falls on the same UTC date (06:00 or 07:00 UTC), and each
/// hour's local time is that midnight plus its offset from the issue time. This stays correct
/// across Alberta's 2026 move to permanent UTC-6 whatever tz data the host has.
/// </remarks>
public static class TrackerReader
{
    public static async Task<IReadOnlyList<ForecastHour>> ReadAsync(Stream stream, CancellationToken ct = default)
    {
        var result = await ParquetSerializer.DeserializeAsync<TrackerRow>(stream, cancellationToken: ct);
        return result.Data.Select(ToHour).ToList();
    }

    private static ForecastHour ToHour(TrackerRow r)
    {
        var hourStart = Utc(Required(r.HourStartUtc));
        var issue = Utc(Required(r.IssueTime));
        var issueDate = DateOnly.FromDateTime(issue.UtcDateTime);
        return new ForecastHour(
            HourStartUtc: hourStart,
            IssueDate: issueDate,
            TimeLocal: issueDate.ToDateTime(TimeOnly.MinValue) + (hourStart - issue),
            HourEnding: Required(r.HourLocal) + 1,
            P10: Required(r.P10),
            P50: Required(r.P50),
            P90: Required(r.P90),
            PSpike: Required(r.PSpike),
            SpikeAlert: r.SpikeAlert == 1,
            PoolPrice: Value(r.PoolPrice),
            SameHourYesterday: Value(r.SameHourYesterday),
            MinutesAfterIssue: (int)Required(r.MinutesAfterIssue),
            InputsComplete: r.InputsComplete == true,
            ModelVersion: r.ModelVersion ?? "");
    }

    private static T Required<T>(T? value, [System.Runtime.CompilerServices.CallerArgumentExpression(nameof(value))] string? name = null)
        where T : struct =>
        value ?? throw new InvalidDataException($"tracker file: {name} is missing");

    /// <summary>pandas writes missing floats as NaN.</summary>
    private static double? Value(double? v) => v is null || double.IsNaN(v.Value) ? null : v;

    private static DateTimeOffset Utc(DateTime t) => new(DateTime.SpecifyKind(t, DateTimeKind.Utc));

    /// <summary>The tracker columns this service uses (pandas names; pandas marks every column nullable).</summary>
    private sealed class TrackerRow
    {
        [JsonPropertyName("hour_start_utc")] public DateTime? HourStartUtc { get; set; }
        [JsonPropertyName("issue_time")] public DateTime? IssueTime { get; set; }
        [JsonPropertyName("hour_local")] public int? HourLocal { get; set; }
        [JsonPropertyName("p10")] public double? P10 { get; set; }
        [JsonPropertyName("p50")] public double? P50 { get; set; }
        [JsonPropertyName("p90")] public double? P90 { get; set; }
        [JsonPropertyName("p_spike")] public double? PSpike { get; set; }
        [JsonPropertyName("spike_alert")] public long? SpikeAlert { get; set; }
        [JsonPropertyName("pool_price")] public double? PoolPrice { get; set; }
        [JsonPropertyName("same_hour_yesterday")] public double? SameHourYesterday { get; set; }
        [JsonPropertyName("minutes_after_issue")] public long? MinutesAfterIssue { get; set; }
        [JsonPropertyName("inputs_complete")] public bool? InputsComplete { get; set; }
        [JsonPropertyName("model_version")] public string? ModelVersion { get; set; }
    }
}
