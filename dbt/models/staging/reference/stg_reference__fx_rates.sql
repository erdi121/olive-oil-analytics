select
    cast(month as date) as month_start,
    currency,
    cast(units_per_eur as double) as units_per_eur
from {{ source('reference', 'fx_rates') }}
