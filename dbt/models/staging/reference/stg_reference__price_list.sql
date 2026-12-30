-- A price is valid until the day before the next one starts.
select
    sku,
    cast(valid_from as date) as valid_from,
    coalesce(
        lead(cast(valid_from as date)) over (partition by sku order by valid_from) - 1,
        date '9999-12-31'
    ) as valid_to,
    cast(list_price_eur as decimal(10, 2)) as list_price_eur
from {{ source('reference', 'price_list') }}
