using AlbertaPower.Core;
using DuckDB.NET.Data;

namespace AlbertaPower.Tests;

public class MarketReaderTests
{
    /// <summary>A small warehouse file with the mart's columns: three hours across a UTC midnight.</summary>
    internal static string CreateWarehouse()
    {
        var path = Path.Combine(Path.GetTempPath(), $"warehouse-{Guid.NewGuid():N}.duckdb");
        using var connection = new DuckDBConnection($"Data Source={path}");
        connection.Open();
        using var command = connection.CreateCommand();
        command.CommandText = """
            create table fct_hourly_market (
                hour_start_utc timestamp, pool_price double, load_actual double, load_forecast bigint,
                wind_forecast double, wind_actual double, solar_forecast double, solar_actual double,
                outage_thermal_mw bigint, available_dispatchable_mw bigint);
            insert into fct_hourly_market values
                ('2026-12-20 22:00', 40.5, 10500, 10400, 900, 950, 0, 0, 1200, 11000),
                ('2026-12-20 23:00', 55.0, 10600, 10650, 800, null, 0, 0, 1200, 11000),
                ('2026-12-21 00:00', 0.0, 10300, 10350, 1500, 1600, 0, 0, null, null);
            """;
        command.ExecuteNonQuery();
        return path;
    }

    [Fact]
    public async Task Reads_hours_in_range_with_nulls_and_integer_columns()
    {
        var reader = new MarketReader(new WarehouseOptions { Path = CreateWarehouse() });

        var hours = await reader.ReadAsync(new DateTime(2026, 12, 20, 23, 0, 0, DateTimeKind.Utc),
            new DateTime(2026, 12, 22, 0, 0, 0, DateTimeKind.Utc));

        Assert.Equal(2, hours.Count);
        Assert.Equal(new DateTime(2026, 12, 20, 23, 0, 0, DateTimeKind.Utc), hours[0].HourStartUtc);
        Assert.Equal(DateTimeKind.Utc, hours[0].HourStartUtc.Kind);
        Assert.Equal(55.0, hours[0].PoolPrice);
        Assert.Equal(10650, hours[0].LoadForecast);
        Assert.Null(hours[0].WindActual);
        Assert.Null(hours[1].OutageThermalMw);
    }

    [Fact]
    public async Task Leaves_the_warehouse_free_for_the_python_pipeline()
    {
        var path = CreateWarehouse();
        await new MarketReader(new WarehouseOptions { Path = path }).ReadAsync(DateTime.MinValue, DateTime.MaxValue);

        // A writer can open the file once the read has finished.
        using var writer = new DuckDBConnection($"Data Source={path}");
        writer.Open();
    }
}
