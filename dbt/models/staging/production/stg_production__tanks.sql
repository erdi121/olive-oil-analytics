select
    tank_code,
    cast(capacity_litres as integer) as capacity_litres,
    case oil_group
        when 'EV' then 'Extra virgin'
        when 'EH' then 'Extra virgin, early harvest'
        when 'V' then 'Virgin'
        when 'L' then 'Lampante'
    end as oil_type
from {{ source('production', 'tanks') }}
