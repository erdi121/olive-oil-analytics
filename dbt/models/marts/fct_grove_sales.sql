-- Follows every sold bottle back to the groves: sale -> lot -> batch -> delivery -> grove.
-- Net sales are split by units over lots, by litres over batches and by weight over groves.
-- Credit notes are left out, because they do not name a lot.
with line_value as (
    select
        invoice_no,
        sku,
        invoice_date,
        net_sales_eur / units as net_sales_per_unit
    from {{ ref('fct_sales') }}
    where document_type = 'Invoice' and units > 0
),

lot_sales as (
    select
        date_trunc('month', line_value.invoice_date)::date as month_start,
        shipments.lot_code,
        sum(shipments.units * products.litres_per_unit) as litres,
        sum(shipments.units * line_value.net_sales_per_unit) as net_sales_eur
    from {{ ref('stg_production__shipments') }} as shipments
    inner join line_value using (invoice_no, sku)
    inner join {{ ref('stg_production__products') }} as products using (sku)
    group by all
),

batch_share as (
    select
        lot_code,
        batch_no,
        litres / sum(litres) over (partition by lot_code) as share
    from {{ ref('stg_production__lot_blends') }}
),

grove_share as (
    select
        batch_no,
        grove_code,
        sum(net_kg) / sum(sum(net_kg)) over (partition by batch_no) as share
    from {{ ref('int_deliveries__pressed') }}
    where batch_no is not null
    group by batch_no, grove_code
)

select
    lot_sales.month_start,
    grove_share.grove_code,
    round(sum(lot_sales.litres * batch_share.share * grove_share.share), 2) as litres,
    round(sum(lot_sales.net_sales_eur * batch_share.share * grove_share.share), 2) as net_sales_eur
from lot_sales
inner join batch_share using (lot_code)
inner join grove_share using (batch_no)
group by all
