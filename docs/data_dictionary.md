# Data dictionary

| Table | Column | Type | Units | Source | Known at |
|---|---|---|---|---|---|
| stg_pool_price | hour_start_utc | timestamp | UTC | AESO | settlement |
| stg_pool_price | pool_price | float | CAD/MWh | AESO | settlement |

_To be completed as sources are ingested. "Known at" records when each value
becomes available, which drives the point-in-time feature rules._
