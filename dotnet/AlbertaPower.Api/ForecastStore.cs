using AlbertaPower.Core;
using Microsoft.Extensions.Caching.Memory;

namespace AlbertaPower.Api;

/// <summary>Tracker hours, cached: the data branch changes at most once an hour.</summary>
public sealed class ForecastStore(ITrackerSource source, IMemoryCache cache)
{
    private static readonly TimeSpan CacheFor = TimeSpan.FromMinutes(10);

    public async Task<IReadOnlyList<ForecastHour>> HoursAsync(CancellationToken ct) =>
        (await cache.GetOrCreateAsync("tracker", entry =>
        {
            entry.AbsoluteExpirationRelativeToNow = CacheFor;
            return source.LoadAsync(ct);
        }))!;

    public async Task<IReadOnlyList<DailyForecast>> DaysAsync(CancellationToken ct) =>
        (await HoursAsync(ct))
            .GroupBy(h => h.IssueDate)
            .OrderBy(g => g.Key)
            .Select(g => DailyForecast.From(g.OrderBy(h => h.HourStartUtc).ToList()))
            .ToList();
}
