select
    grove_code,
    grove_name,
    area,
    variety,
    hectares,
    trees,
    planted_year,
    is_irrigated,
    distance_km
from {{ ref('stg_production__groves') }}
