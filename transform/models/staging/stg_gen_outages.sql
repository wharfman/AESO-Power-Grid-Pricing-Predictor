-- Generator outages and available capability (MW). Past hours are AESO's final
-- record, not what was known in advance; features/ uses only the hour before issue.
select
    hour_start_utc,
    outage_thermal_mw,
    available_dispatchable_mw
from {{ source('raw', 'raw_gen_outages') }}
