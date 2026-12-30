select
    delivery_no,
    grove_code,
    batch_no,
    received_at::date as received_date,
    crop_year,
    harvested_at,
    received_at,
    pressed_at,
    net_kg,
    hours_to_press
from {{ ref('int_deliveries__pressed') }}
