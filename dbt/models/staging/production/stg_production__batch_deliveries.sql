select
    batch_no,
    delivery_no
from {{ source('production', 'batch_deliveries') }}
