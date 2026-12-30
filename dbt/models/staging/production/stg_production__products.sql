select
    sku,
    name as product_name,
    case oil_group
        when 'EV' then 'Extra virgin'
        when 'EH' then 'Extra virgin, early harvest'
        when 'V' then 'Virgin'
        when 'L' then 'Lampante'
    end as oil_type,
    pack,
    cast(litres_per_unit as decimal(6, 2)) as litres_per_unit,
    cast(units_per_carton as integer) as units_per_carton,
    cast(packaging_cost_eur as decimal(6, 2)) as packaging_cost_eur
from {{ source('production', 'products') }}
