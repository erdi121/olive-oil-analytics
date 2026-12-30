-- Adds the batch each delivery went into and how long its olives waited.
select
    deliveries.delivery_no,
    deliveries.grove_code,
    links.batch_no,
    deliveries.harvested_at,
    deliveries.received_at,
    batches.started_at as pressed_at,
    deliveries.net_kg,
    round(date_diff('minute', deliveries.harvested_at, batches.started_at) / 60.0, 1) as hours_to_press,
    {{ crop_year('deliveries.received_at') }} as crop_year,
    deliveries.was_weighed_in_tonnes,
    deliveries.had_impossible_harvest_time
from {{ ref('stg_production__deliveries') }} as deliveries
left join {{ ref('stg_production__batch_deliveries') }} as links using (delivery_no)
left join {{ ref('stg_production__batches') }} as batches using (batch_no)
