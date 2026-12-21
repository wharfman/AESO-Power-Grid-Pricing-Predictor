-- Hourly pool price, one row per settled hour, keyed on UTC hour start.
-- Future hours (not yet settled) are dropped.
select
    hour_start_utc,
    pool_price,
    aeso_price_forecast
from {{ source('raw', 'raw_pool_price') }}
where pool_price is not null
