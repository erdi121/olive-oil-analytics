-- Converts every line to EUR and adds the costs that belong to it.
-- A credit note has no cost of its own: the returned bottles are written off.
with lines as (
    select
        sales.*,
        sales.units * products.litres_per_unit as litres,
        sales.net_amount / fx.units_per_eur as net_sales_eur,
        sales.units * prices.list_price_eur as list_value_eur,
        if(sales.units > 0, sales.units * products.packaging_cost_eur, 0) as packaging_cost_eur
    from {{ ref('stg_accounting__sales_lines') }} as sales
    inner join {{ ref('stg_production__products') }} as products using (sku)
    inner join {{ ref('stg_reference__fx_rates') }} as fx
        on
            sales.currency = fx.currency
            and date_trunc('month', sales.invoice_date) = fx.month_start
    inner join {{ ref('stg_reference__price_list') }} as prices
        on
            sales.sku = prices.sku
            and sales.invoice_date between prices.valid_from and prices.valid_to
)

select
    lines.*,
    coalesce(shipped.oil_cost_eur, 0) as oil_cost_eur,
    -- One freight bill covers the whole invoice, so it is split by litres.
    coalesce(
        freight.freight_cost_eur
        * lines.litres / nullif(sum(lines.litres) over (partition by lines.invoice_no), 0),
        0
    ) as freight_cost_eur
from lines
left join {{ ref('int_sales_lines__shipped') }} as shipped
    on
        lines.invoice_no = shipped.invoice_no
        and lines.sku = shipped.sku
left join {{ ref('stg_accounting__freight') }} as freight
    on lines.invoice_no = freight.invoice_no
