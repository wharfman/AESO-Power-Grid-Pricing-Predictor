-- One row per settled hour joining price, load and renewables.
-- Holds actuals and forecasts side by side; point-in-time selection happens in features/.
select
    p.hour_start_utc,
    p.pool_price,
    p.aeso_price_forecast,
    l.load_actual,
    l.load_forecast,
    r.wind_forecast,
    r.wind_forecast_min,
    r.wind_forecast_max,
    r.wind_capacity_mw,
    r.wind_actual,
    r.solar_forecast,
    r.solar_capacity_mw,
    r.solar_actual,
    o.outage_thermal_mw,
    o.available_dispatchable_mw
from {{ ref('stg_pool_price') }} p
left join {{ ref('stg_load') }} l using (hour_start_utc)
left join {{ ref('stg_wind_solar') }} r using (hour_start_utc)
left join {{ ref('stg_gen_outages') }} o using (hour_start_utc)
