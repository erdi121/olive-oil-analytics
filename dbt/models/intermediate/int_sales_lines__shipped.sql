-- What was physically shipped for an invoice line, and what that oil had cost.
select
    shipments.invoice_no,
    shipments.sku,
    sum(shipments.units) as units_shipped,
    sum(shipments.units * products.litres_per_unit * lots.oil_cost_eur_per_litre) as oil_cost_eur
from {{ ref('stg_production__shipments') }} as shipments
inner join {{ ref('stg_production__products') }} as products using (sku)
inner join {{ ref('int_lots__costed') }} as lots using (lot_code)
group by all
