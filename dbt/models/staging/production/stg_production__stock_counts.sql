select
    cast(counted_on as date) as counted_on,
    stock_type,
    item,
    cast(quantity as double) as quantity
from {{ source('production', 'stock_counts') }}
