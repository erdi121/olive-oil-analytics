-- One row per invoice. An order can lose money even if every line on it looks fine, because the
-- freight bill has a minimum charge.
with orders as (
    select
        invoice_no,
        min(invoice_date) as invoice_date,
        min(customer_key) as customer_key,
        sum(litres) as litres,
        sum(net_sales_eur) as net_sales_eur,
        sum(freight_cost_eur) as freight_cost_eur,
        sum(margin_eur) as margin_eur
    from {{ ref('fct_sales') }}
    where document_type = 'Invoice'
    group by invoice_no
)

select
    *,
    margin_eur < 0 as loses_money,
    case
        when net_sales_eur < 250 then 'Under €250'
        when net_sales_eur < 500 then '€250–500'
        when net_sales_eur < 750 then '€500–750'
        when net_sales_eur < 1000 then '€750–1,000'
        else 'Over €1,000'
    end as order_size,
    least(floor(net_sales_eur / 250), 4)::integer + 1 as order_size_order
from orders
