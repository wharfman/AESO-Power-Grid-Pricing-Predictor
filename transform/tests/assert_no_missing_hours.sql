-- Fails if the hourly series has gaps. Keyed on UTC, so DST days need no special case.
select hour_start_utc, prev_hour
from (
    select hour_start_utc, lag(hour_start_utc) over (order by hour_start_utc) as prev_hour
    from {{ ref('fct_hourly_market') }}
)
where prev_hour is not null and hour_start_utc - prev_hour <> interval 1 hour
