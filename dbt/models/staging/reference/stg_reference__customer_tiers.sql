select
    customer_code,
    cast(valid_from as date) as valid_from,
    tier
from {{ source('reference', 'customer_tiers') }}
