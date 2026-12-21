-- Alberta internal load: actual and AESO forecast (MW).
select
    hour_start_utc,
    load_actual,
    load_forecast
from {{ source('raw', 'raw_load') }}
