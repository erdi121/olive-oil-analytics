select
    crop_year,
    cast(oil_cost_eur_per_litre as decimal(6, 2)) as oil_cost_eur_per_litre
from {{ source('reference', 'oil_costs') }}
