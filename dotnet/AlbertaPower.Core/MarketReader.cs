using DuckDB.NET.Data;

namespace AlbertaPower.Core;

/// <summary>One settled hour from the warehouse mart fct_hourly_market (actuals and AESO forecasts).</summary>
/// <param name="HourStartUtc">Hour beginning, UTC.</param>
public sealed record MarketHour(
    DateTime HourStartUtc,
    double? PoolPrice,
    double? LoadActual,
    double? LoadForecast,
    double? WindForecast,
    double? WindActual,
    double? SolarForecast,
    double? SolarActual,
    double? OutageThermalMw,
    double? AvailableDispatchableMw);

public sealed class WarehouseOptions
{
    /// <summary>The DuckDB file built by ingest + dbt (same default as WAREHOUSE_PATH).</summary>
    public string Path { get; set; } = "data/warehouse.duckdb";
}

/// <summary>Reads the DuckDB warehouse read-only, so the Python pipeline keeps ownership of it.</summary>
public sealed class MarketReader(WarehouseOptions options)
{
    private const string Sql = """
        select hour_start_utc, pool_price, load_actual, load_forecast, wind_forecast, wind_actual,
               solar_forecast, solar_actual, outage_thermal_mw, available_dispatchable_mw
        from fct_hourly_market
        where hour_start_utc >= $from and hour_start_utc < $to
        order by hour_start_utc
        """;

    /// <summary>Hours with fromUtc &lt;= hour_start_utc &lt; toUtc.</summary>
    public async Task<IReadOnlyList<MarketHour>> ReadAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default)
    {
        await using var connection = new DuckDBConnection($"Data Source={options.Path};ACCESS_MODE=READ_ONLY");
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = Sql;
        command.Parameters.Add(new DuckDBParameter("from", fromUtc));
        command.Parameters.Add(new DuckDBParameter("to", toUtc));

        var hours = new List<MarketHour>();
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            double? Num(int i) => reader.IsDBNull(i) ? null : Convert.ToDouble(reader.GetValue(i));
            hours.Add(new MarketHour(
                DateTime.SpecifyKind(reader.GetDateTime(0), DateTimeKind.Utc),
                Num(1), Num(2), Num(3), Num(4), Num(5), Num(6), Num(7), Num(8), Num(9)));
        }

        return hours;
    }
}
