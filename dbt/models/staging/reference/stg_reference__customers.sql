select
    customer_code,
    name as customer_name,
    segment,
    channel,
    country_code,
    cast(customer_since as date) as customer_since
from {{ source('reference', 'customers') }}
