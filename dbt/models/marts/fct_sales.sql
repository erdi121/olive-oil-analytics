select
    sales.sales_line_id,
    sales.invoice_no,
    sales.document_type,
    sales.invoice_date,
    customers.customer_key,
    sales.sku,
    sales.units_ordered,
    sales.units,
    sales.litres,
    round(sales.list_value_eur, 2) as list_value_eur,
    round(sales.net_sales_eur, 2) as net_sales_eur,
    round(sales.oil_cost_eur, 2) as oil_cost_eur,
    round(sales.packaging_cost_eur, 2) as packaging_cost_eur,
    round(sales.freight_cost_eur, 2) as freight_cost_eur,
    round(
        sales.net_sales_eur - sales.oil_cost_eur - sales.packaging_cost_eur - sales.freight_cost_eur, 2
    ) as margin_eur
from {{ ref('int_sales_lines__costed') }} as sales
inner join {{ ref('dim_customer') }} as customers
    on
        sales.customer_code = customers.customer_code
        and sales.invoice_date between customers.valid_from and customers.valid_to
