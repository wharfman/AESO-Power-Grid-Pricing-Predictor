using System.Net;

namespace AlbertaPower.Core;

/// <summary>Where tracker files come from.</summary>
public interface ITrackerSource
{
    Task<IReadOnlyList<ForecastHour>> LoadAsync(CancellationToken ct = default);
}

public sealed class LiveDataOptions
{
    /// <summary>Raw URL of the data branch (same source as the Streamlit Live page).</summary>
    public string BaseUrl { get; set; } =
        "https://raw.githubusercontent.com/wharfman/AESO-Power-Grid-Pricing-Predictor/data";

    /// <summary>Optional local live_data folder; used instead of BaseUrl when set.</summary>
    public string? LocalDir { get; set; }

    /// <summary>First tracker month (YYYY-MM).</summary>
    public string StartMonth { get; set; } = "2026-12";
}

/// <summary>
/// Reads tracker/YYYY-MM.parquet for every month from StartMonth to the current Alberta month,
/// from a local folder or the data branch. Missing months are skipped.
/// </summary>
public sealed class TrackerSource(HttpClient http, LiveDataOptions options, TimeProvider clock) : ITrackerSource
{
    // Alberta has been on permanent UTC-6 since 2026-11-01.
    private static readonly TimeSpan AlbertaOffset = TimeSpan.FromHours(-6);

    public async Task<IReadOnlyList<ForecastHour>> LoadAsync(CancellationToken ct = default)
    {
        var hours = new List<ForecastHour>();
        foreach (var month in Months())
        {
            await using var stream = await OpenAsync($"tracker/{month}.parquet", ct);
            if (stream is not null)
            {
                hours.AddRange(await TrackerReader.ReadAsync(stream, ct));
            }
        }

        return hours.OrderBy(h => h.HourStartUtc).ToList();
    }

    private IEnumerable<string> Months()
    {
        var start = DateOnly.ParseExact(options.StartMonth + "-01", "yyyy-MM-dd");
        var now = DateOnly.FromDateTime(clock.GetUtcNow().ToOffset(AlbertaOffset).DateTime);
        for (var m = start; m <= now; m = m.AddMonths(1))
        {
            yield return m.ToString("yyyy-MM");
        }
    }

    private async Task<Stream?> OpenAsync(string path, CancellationToken ct)
    {
        if (!string.IsNullOrEmpty(options.LocalDir))
        {
            var file = Path.Combine(options.LocalDir, path);
            return File.Exists(file) ? File.OpenRead(file) : null;
        }

        var response = await http.GetAsync($"{options.BaseUrl.TrimEnd('/')}/{path}", ct);
        if (response.StatusCode == HttpStatusCode.NotFound)
        {
            return null;
        }

        response.EnsureSuccessStatusCode();
        // Parquet needs a seekable stream.
        var buffer = new MemoryStream();
        await response.Content.CopyToAsync(buffer, ct);
        buffer.Position = 0;
        return buffer;
    }
}
