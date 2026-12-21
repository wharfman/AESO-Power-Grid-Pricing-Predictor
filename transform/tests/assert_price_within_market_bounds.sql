-- Fails if any pool price is outside the $0 to $999.99/MWh market bounds.
select * from {{ ref('stg_pool_price') }}
where pool_price < 0 or pool_price > 999.99
