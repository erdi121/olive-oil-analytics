select lots.lot_code, lots.litres, sum(blends.litres) as blend_litres
from {{ ref('stg_production__lots') }} as lots
left join {{ ref('stg_production__lot_blends') }} as blends using (lot_code)
group by all
having abs(lots.litres - coalesce(sum(blends.litres), 0)) > 0.1
