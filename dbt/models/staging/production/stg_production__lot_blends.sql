select
    lot_code,
    batch_no,
    cast(litres as double) as litres
from {{ source('production', 'lot_blends') }}
