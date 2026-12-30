select
    cast(movement_id as integer) as movement_id,
    cast(moved_at as timestamp) as moved_at,
    tank_code,
    kind,
    cast(litres as decimal(12, 2)) as litres,
    batch_no,
    lot_code,
    other_tank
from {{ source('production', 'tank_movements') }}
