-- A truck never carries less than 20 kg, so a smaller weight was typed in tonnes.
-- Olives cannot arrive before they are picked, so such a picking time is not used.
with source as (
    select
        delivery_no,
        grove_code,
        cast(harvested_at as timestamp) as harvested_at,
        cast(received_at as timestamp) as received_at,
        cast(net_weight as double) as net_weight
    from {{ source('production', 'deliveries') }}
)

select
    delivery_no,
    grove_code,
    case when harvested_at <= received_at then harvested_at end as harvested_at,
    received_at,
    cast(round(if(net_weight < 20, net_weight * 1000, net_weight)) as integer) as net_kg,
    net_weight < 20 as was_weighed_in_tonnes,
    harvested_at > received_at as had_impossible_harvest_time
from source
