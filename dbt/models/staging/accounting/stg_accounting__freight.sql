select
    invoice_no,
    cast(freight_cost_eur as decimal(12, 2)) as freight_cost_eur
from {{ source('accounting', 'freight') }}
