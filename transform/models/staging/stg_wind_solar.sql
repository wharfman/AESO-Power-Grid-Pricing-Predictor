-- Wind and solar forecast and actual generation by hour (MW).
select
    coalesce(w.hour_start_utc, s.hour_start_utc) as hour_start_utc,
    w.forecast_opt as wind_forecast,
    w.forecast_min as wind_forecast_min,
    w.forecast_max as wind_forecast_max,
    w.capacity_mw  as wind_capacity_mw,
    w.actual       as wind_actual,
    s.forecast_opt as solar_forecast,
    s.capacity_mw  as solar_capacity_mw,
    s.actual       as solar_actual
from {{ source('raw', 'raw_wind') }} w
full outer join {{ source('raw', 'raw_solar') }} s using (hour_start_utc)
