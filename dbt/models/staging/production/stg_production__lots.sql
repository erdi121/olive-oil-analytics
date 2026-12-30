select
    lot_code,
    sku,
    tank_code,
    cast(bottled_at as timestamp) as bottled_at,
    cast(litres as decimal(12, 2)) as litres,
    cast(units as integer) as units
from {{ source('production', 'lots') }}
