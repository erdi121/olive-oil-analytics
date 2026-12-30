-- A lot can hold oil from two harvests, so its oil cost is the average weighted by litres.
select
    lots.lot_code,
    lots.sku,
    lots.bottled_at,
    lots.units,
    lots.litres,
    sum(blends.litres * costs.oil_cost_eur_per_litre) / sum(blends.litres) as oil_cost_eur_per_litre
from {{ ref('stg_production__lots') }} as lots
inner join {{ ref('stg_production__lot_blends') }} as blends using (lot_code)
inner join {{ ref('stg_production__batches') }} as batches using (batch_no)
inner join {{ ref('stg_reference__oil_costs') }} as costs
    on {{ crop_year('batches.started_at') }} = costs.crop_year
group by all
