select
    grove_code,
    name as grove_name,
    area,
    variety,
    cast(hectares as decimal(6, 1)) as hectares,
    cast(trees as integer) as trees,
    cast(planted_year as integer) as planted_year,
    cast(irrigated as boolean) as is_irrigated,
    cast(distance_km as integer) as distance_km
from {{ source('production', 'groves') }}
