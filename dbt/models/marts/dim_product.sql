select
    sku,
    product_name,
    oil_type,
    pack,
    litres_per_unit,
    units_per_carton,
    packaging_cost_eur
from {{ ref('stg_production__products') }}
