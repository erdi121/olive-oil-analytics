select
    batch_no,
    cast(started_at as timestamp) as started_at,
    cast(finished_at as timestamp) as finished_at,
    cast(malaxing_temp_c as decimal(4, 1)) as malaxing_temp_c,
    cast(malaxing_minutes as integer) as malaxing_minutes,
    cast(oil_litres as integer) as oil_litres
from {{ source('production', 'batches') }}
